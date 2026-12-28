"""Part genotype of the xref stage (60-validate-genotype 3; D2): the Tahoe cell-line metadata written as recorded,
joined to the lines, and the line groups every recorded field value defines, tested by the set test of the comparisons
stage (comparisons.test_groups) on every gene (response, baseline) and every drug-dose (cells, selectivity), once over
all lines and once with arrangements inside organs. Pseudo units of the same sizes, drawn without regard to any record,
are tested the same way (the label-free reference rate). Organ x line-group tables for the units and for the
comparisons low-count sets, and an organ x drug-dose test of sel_z.

Every value under xref/genotype/ comes from the metadata or from a line group defined by it (role xref). Columns of the
metadata are read by position from xref_registry.XREF_SOURCE_COLUMNS["cell_line"]. No unit, test, order or cut reads
a flag: the flags of the part (registry part validate_genotype) are computed from the finished files. Outputs: FileSpecs
in tahoemap/schema_parts/validate_genotype.py."""

import glob
import hashlib
import math
import os
import re
import time

import numpy as np
import pandas as pd

from .. import common, flags, keys, schema, xref_registry
from .. import tlib as tl
from . import info_base, info_finish

CONTRACT = "2.0.0"
PART_VERSION = 1
PART = "genotype"
GT = "xref/genotype"

N_PSEUDO = 60
PSEUDO_DRAWS = 200
PSEUDO_PHI = 0.3
PSEUDO_PHI_CSET = 0.5
PSEUDO_CSET_SIDE = 5
ORGAN_PERMS = 2000
ANTI_MIN_LINES = 6
GENO_BLOCK_UNITS = 8

KINDS = ("response", "baseline", "cells", "selectivity")
GENE_KINDS = ("response", "baseline")
KIND_NAMES = {0: "any record", 1: "inferred effect", 2: "variant type", 3: "zygosity", 4: "change", 5: "codon",
              6: "gene type", 7: "suite hotspot"}
CODON_RE = re.compile(r"^(?:p\.)?([A-Z])(\d+)([A-Z*])$")
SEP = "\x1f"
# suite list (suite_list:genotype_hotspots): the e1e107c HOTSPOTS of tahoemap/direction.py, read only with
# --with-suite-lists (kind 7 definitions)
SUITE_HOTSPOTS = {
    "PIK3CA": {"changes": ("E542K", "E545K", "H1047R", "H1047L"), "missense_codons": (),
               "source": "Samuels Y et al. 2004, Science 304:554 (doi:10.1126/science.1096502, PMID 15016963)"},
    "TP53": {"changes": (), "missense_codons": ("R175", "G245", "R248", "R249", "R273", "R282"),
             "source": "Baugh EH et al. 2018, Cell Death Differ 25:154 (doi:10.1038/cdd.2017.180, PMID 29099487)"}}
SUITE_HOTSPOT_SOURCE = "suite_list:genotype_hotspots"
IDENTITY_COLUMNS = ("cell_name", "Cell_ID_DepMap", "Cell_ID_Cellosaur")
OUT_FIELDS = ("organ", "rec_gene", "rec_zygosity", "rec_variant_type", "rec_change", "rec_infer_dm",
              "rec_gene_type_dm")
INPUTS = {"file_index": "atlas/file_index.json", "keys_lines": "atlas/effects/keys/lines.parquet",
          "lines_csv": "atlas/effects/lines.csv", "keys_genes": "atlas/effects/keys/genes.parquet",
          "effects_info": "atlas/effects/info.json", "side": "comparisons/gene_line/side.npy",
          "line_sets": "comparisons/line_sets.parquet", "comparisons_info": "comparisons/info.json",
          "drug_line_response": "tables/drug_line_response.parquet", "reference_genes": "reference/genes.parquet",
          "hgnc_symbols": "reference/hgnc_symbols.parquet"}
# bytes per unit of the part's holds (need_part)
META_ROW_BYTES = 300
DEF_ROW_BYTES = 200
FRAME_GENE_BYTES = 150
FRAME_DD_BYTES = 100
OUT_GENE_BYTES = 146
RESP_ARRAY_BYTES = 81        # bytes per (unit, gene) of the response arrays
BASE_ARRAY_BYTES = 65
DD_ARRAY_BYTES = 85          # cells and selectivity together: 2 x (17 x 4 + 2 x 2 + 1) ... per (unit, dd)
ORGAN_ROW_BYTES = 40
Q_BH_BYTES = 20              # common.bh_log10 per test of a family: the order (int32), the sorted copy and the result
U_D_PLAN = 400               # definition units assumed by need_part before the metadata is read
S0_PLAN_FRAC = 0.319         # comparisons' S0 estimate (round(0.319 G))
Q_PLAN = 25                  # organs assumed by need_part


def log(msg):
    tl.log(msg)


def _p(out, rel):
    return os.path.join(out, *rel.split("/"))


def _exists(out, rel):
    return os.path.exists(_p(out, rel))


def _text(v) -> str:
    """A recorded field as text: '' for a missing value (None, NaN), else str(v) as recorded."""
    if v is None:
        return ""
    if isinstance(v, float) and math.isnan(v):
        return ""
    try:
        if pd.isna(v):
            return ""
    except (TypeError, ValueError):
        pass
    return str(v)


# ----------------------------------------------------------------------------- 3.1 locating the metadata
def _norm(p) -> str:
    return os.path.normpath(str(p).replace("\\", "/"))


def _key(p) -> str:
    return os.path.normcase(os.path.realpath(p))


def _glob_data(data):
    for pat in ("cell_line_metadata*.parquet", os.path.join("metadata", "cell_line_metadata*.parquet"),
                os.path.join("*", "cell_line_metadata*.parquet")):
        files = sorted(glob.glob(os.path.join(data, pat)))
        if files:
            return files
    return []


def locate_metadata(out: str, data: str | None) -> dict:
    """The cell-line metadata files (3.1): {"status": "read" | "not_found" | "unreadable", "paths", "candidates",
    "error"}. Candidates from atlas/file_index.json["cell_line"] (both separators normalised; a path written on another
    machine re-rooted on `data` when file_index["data_dir"] is its prefix, else its base name searched under `data`),
    then the e1e107c globs under `data`; duplicates removed by normcase(realpath). The status 'read' is set by the
    reader (read_metadata); a file that exists is a candidate."""
    cands, found = [], []
    fi = common.read_json(_p(out, INPUTS["file_index"])) or {}
    data_dir = _text(fi.get("data_dir")) if isinstance(fi, dict) else ""
    listed = list(fi.get("cell_line") or []) if isinstance(fi, dict) else []
    for raw in listed:
        p = _norm(raw)
        cands.append(p)
        if os.path.exists(p):
            found.append(p)
            continue
        if data:
            dd = _norm(data_dir) if data_dir else ""
            pc, dc = os.path.normcase(p), os.path.normcase(dd)
            if dd and (pc == dc or pc.startswith(dc.rstrip("/\\") + os.sep) or pc.startswith(dc.rstrip("/\\") + "/")):
                rel = p[len(dd):].lstrip("/\\")
                q = os.path.join(data, *re.split(r"[\\/]", rel))
                cands.append(q)
                if os.path.exists(q):
                    found.append(q)
                    continue
            base = re.split(r"[\\/]", p)[-1]
            for pat in (base, os.path.join("metadata", base), os.path.join("*", base)):
                hits = sorted(glob.glob(os.path.join(data, pat)))
                cands += hits
                if hits:
                    found += hits
                    break
    if not found and data:
        hits = _glob_data(data)
        cands += hits
        found += hits
    seen, paths = set(), []
    for p in found:
        k = _key(p)
        if k not in seen:
            seen.add(k)
            paths.append(p)
    paths.sort(key=_key)
    return {"status": "read" if paths else "not_found", "paths": paths, "candidates": cands, "error": ""}


def read_metadata(loc: dict) -> pd.DataFrame | None:
    """The metadata rows of the located files, in path order (every row, every value as recorded); None when no file;
    sets loc["status"] = "unreadable" with the exception class and message when pd.read_parquet raises."""
    if not loc["paths"]:
        loc["status"] = "not_found"
        return None
    want = list(IDENTITY_COLUMNS) + list(xref_registry.XREF_SOURCE_COLUMNS["cell_line"])
    frames = []
    for p in loc["paths"]:
        try:
            df = pd.read_parquet(p)
        except Exception as e:  # noqa: BLE001  (status 'unreadable' with the error recorded; nothing else caught)
            loc["status"] = "unreadable"
            loc["error"] = f"{type(e).__name__}: {e}"[:500]
            return None
        miss = [c for c in want if c not in df.columns]
        for c in miss:
            df[c] = None
        loc.setdefault("columns_not_read", 0)
        loc["columns_not_read"] = max(loc["columns_not_read"], len([c for c in df.columns if c not in want]))
        frames.append(df[want])
    loc["status"] = "read"
    return pd.concat(frames, ignore_index=True)


# ----------------------------------------------------------------------------- 3.2 records and the line join
def _line_table(out) -> pd.DataFrame:
    """line, cell_line_id, no_line_id (keys) and cell_name (atlas/effects/lines.csv, by cell_line_id)."""
    kl = keys.read(out, "line", ["line", "cell_line_id", "no_line_id"]).sort_values("line").reset_index(drop=True)
    names = np.full(len(kl), "", dtype=object)
    if _exists(out, INPUTS["lines_csv"]):
        lc = pd.read_csv(_p(out, INPUTS["lines_csv"]), dtype=str, keep_default_na=False)
        if "cell_line_id" in lc and "cell_name" in lc:
            m = dict(zip(lc["cell_line_id"].astype(str), lc["cell_name"].astype(str)))
            names = np.array([m.get(_text(x), "") for x in kl["cell_line_id"]], dtype=object)
    kl["cell_name"] = names
    return kl


def join_lines(meta: pd.DataFrame, lines: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """(line, matched_by) per metadata record (rule line_metadata_join): the line whose cell_line_id equals the
    record's Cellosaurus id exactly (1); else the unique line whose cell_name.strip().upper() equals the record's
    (2); else -1 (0)."""
    by_id = {}
    for ln, cid, nl in zip(lines["line"].to_numpy(np.int64), lines["cell_line_id"], lines["no_line_id"]):
        if not bool(nl) and _text(cid):
            by_id.setdefault(_text(cid), int(ln))
    by_name = {}
    for ln, nm in zip(lines["line"].to_numpy(np.int64), lines["cell_name"]):
        k = _text(nm).strip().upper()
        if k:
            by_name.setdefault(k, []).append(int(ln))
    n = len(meta)
    line = np.full(n, -1, dtype=np.int32)
    how = np.zeros(n, dtype=np.int8)
    for i, (cid, nm) in enumerate(zip(meta["Cell_ID_Cellosaur"], meta["cell_name"])):
        c = _text(cid)
        if c and c in by_id:
            line[i], how[i] = by_id[c], 1
            continue
        hits = by_name.get(_text(nm).strip().upper(), [])
        if len(hits) == 1:
            line[i], how[i] = hits[0], 2
    return line, how


def _symbol_index(out, info):
    """The SymbolIndex of rule symbol_tokens: reference/genes.parquet and hgnc_symbols.parquet when the reference stage
    ran, else the Tahoe symbols of atlas/effects/keys/genes.parquet (code 0 only)."""
    from . import crossref
    if _exists(out, INPUTS["reference_genes"]):
        g = xref_registry.read(out, INPUTS["reference_genes"], consumer=__name__,
                               columns=["col", "symbol", "hgnc_symbol"])
        h = xref_registry.read(out, INPUTS["hgnc_symbols"], consumer=__name__) \
            if _exists(out, INPUTS["hgnc_symbols"]) else pd.DataFrame(columns=["hgnc_id", "kind", "symbol", "cols"])
        return crossref.symbol_index(g, h)
    info["inputs_missing"].append({"path": INPUTS["reference_genes"], "units": [f"{GT}/records.parquet:cols",
                                                                              f"{GT}/definitions.parquet:cols"]})
    kg = keys.read(out, "gene", ["col", "symbol"])
    g = pd.DataFrame({"col": kg["col"], "symbol": kg["symbol"].fillna("").astype(str), "hgnc_symbol": ""})
    return crossref.symbol_index(g, pd.DataFrame(columns=["hgnc_id", "kind", "symbol", "cols"]))


def records_table(meta, lines, idx) -> pd.DataFrame:
    """records.parquet (3.2): every metadata row, fields as recorded ('' for an empty field), its line, its digest."""
    from . import crossref
    src = xref_registry.XREF_SOURCE_COLUMNS["cell_line"]
    n = len(meta) if meta is not None else 0
    cols = {f: [] for f in OUT_FIELDS}
    if n:
        for f, sc in zip(OUT_FIELDS, src):
            cols[f] = [_text(v) for v in meta[sc]]
        line, how = join_lines(meta, lines)
        ident = {k: [_text(v) for v in meta[k]] for k in IDENTITY_COLUMNS}
    else:
        line, how = np.zeros(0, np.int32), np.zeros(0, np.int8)
        ident = {k: [] for k in IDENTITY_COLUMNS}
    dig = [hashlib.blake2b(SEP.join(cols[f][i] for f in OUT_FIELDS).encode("utf-8"), digest_size=8).hexdigest()
           for i in range(n)]
    tok = {}
    cl = []
    for g in cols["rec_gene"]:
        if g not in tok:
            tok[g] = np.asarray(crossref.tokens_of(g, idx) if g.strip() else [], dtype=np.int32)
        cl.append(tok[g])
    df = pd.DataFrame({"line": line.astype(np.int32), "line_tie": line.astype(np.int32),
                       "matched_by": how.astype(np.int8), "record_digest": pd.Series(dig, dtype=object),
                       "n_identical": np.zeros(n, dtype=np.int16),
                       "meta_cell_name": pd.Series(ident["cell_name"], dtype=object),
                       "meta_cellosaurus_id": pd.Series(ident["Cell_ID_Cellosaur"], dtype=object),
                       "meta_depmap_id": pd.Series(ident["Cell_ID_DepMap"], dtype=object),
                       **{f: pd.Series(cols[f], dtype=object) for f in OUT_FIELDS},
                       "cols": pd.Series(cl, dtype=object)})
    if n:
        df = df.sort_values(["line", "record_digest", "meta_cellosaurus_id", "meta_cell_name", "meta_depmap_id"],
                            kind="mergesort").reset_index(drop=True)
        df["n_identical"] = df.groupby(["line", "record_digest"])["record_digest"].transform("size").astype(np.int16)
    return df


# ----------------------------------------------------------------------------- 3.3 lines and organs
def lines_table(rec, L) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(lines.parquet, organs.parquet) (3.3)."""
    j = rec[rec["line"] >= 0]
    recorded = np.zeros(L, dtype=bool)
    n_rec = np.zeros(L, dtype=np.int16)
    n_gen = np.zeros(L, dtype=np.int16)
    organ = np.full(L, "", dtype=object)
    n_org = np.zeros(L, dtype=np.int8)
    for ln, d in j.groupby("line", sort=True):
        ln = int(ln)
        recorded[ln] = True
        n_rec[ln] = len(d)
        n_gen[ln] = len({g for g in d["rec_gene"] if g.strip()})
        orgs = sorted({o for o in d["organ"] if o.strip()})
        n_org[ln] = len(orgs)
        organ[ln] = orgs[0] if len(orgs) == 1 else ""
    first = {}
    for ln in range(L):
        if organ[ln]:
            first.setdefault(organ[ln], ln)
    otexts = sorted(first, key=lambda t: first[t])
    code_of = {t: i for i, t in enumerate(otexts)}
    ocode = np.array([code_of.get(organ[ln], -1) if organ[ln] else -1 for ln in range(L)], dtype=np.int16)
    lines = pd.DataFrame({"line": np.arange(L, dtype=np.int32), "recorded": recorded, "n_records": n_rec,
                          "n_genes_recorded": n_gen, "organ": pd.Series(list(organ), dtype=object),
                          "n_organ_texts": n_org, "organ_code": ocode,
                          "flags": pd.Series([""] * L, dtype=object)})
    organs = pd.DataFrame({"organ": np.arange(len(otexts), dtype=np.int16),
                           "organ_text": pd.Series(otexts, dtype=object),
                           "n_lines": np.array([int((ocode == i).sum()) for i in range(len(otexts))], dtype=np.int16),
                           "lines": pd.Series([np.flatnonzero(ocode == i).astype(np.int32)
                                               for i in range(len(otexts))], dtype=object)})
    return lines, organs


# ----------------------------------------------------------------------------- 3.4 definitions
def change_codon(text: str) -> tuple[str, int, str] | None:
    """(reference residue, position, alternative residue) of a substitution 'p.G12C' / 'G12C' with two different
    residues; None otherwise (synonymous, frameshift, other text)."""
    m = CODON_RE.match(str(text or "").strip())
    if not m or m.group(1) == m.group(3):
        return None
    return m.group(1), int(m.group(2)), m.group(3)


def _hotspot_hit(gene, change):
    h = SUITE_HOTSPOTS.get(gene)
    if h is None:
        return False
    c = str(change or "").strip()
    c = c[2:] if c.startswith("p.") else c
    if c in h["changes"]:
        return True
    cd = change_codon(change)
    return cd is not None and f"{cd[0]}{cd[1]}" in h["missense_codons"]


def definitions(records: pd.DataFrame, recorded: np.ndarray, L: int, with_suite_lists: bool) -> pd.DataFrame:
    """The definitions of 3.4 before their co-occurrence, token and heavy-line columns: one row per (gene text,
    kind, value) with alt and cmp line sets, ordered label-free first (n_alt, n_cmp, alt keys, cmp keys, kind, value
    text, gene text); geno_def = position, geno_unit = position of its (alt, cmp) among the distinct pairs."""
    j = records[records["line"] >= 0]
    rec_lines = set(np.flatnonzero(np.asarray(recorded, dtype=bool)).tolist())
    rows = []
    fields = {1: "rec_infer_dm", 2: "rec_variant_type", 3: "rec_zygosity", 4: "rec_change", 6: "rec_gene_type_dm"}
    for g, d in j.groupby("rec_gene", sort=True):
        if not str(g).strip():
            continue
        ln = d["line"].to_numpy(np.int64)
        with_g = set(ln.tolist())
        cmp_ = sorted(rec_lines - with_g)
        cols = d["cols"].iloc[0]

        def add(kind, value, alt, source="cell_line_metadata"):
            alt = sorted(set(alt))
            if alt:
                rows.append((g, kind, value, source, alt, cmp_, sorted(with_g - set(alt)), cols))
        add(0, "", with_g)
        for kind, f in fields.items():
            vals = [v.strip() if kind == 4 else v for v in d[f]]
            for v in sorted({v for v in vals if str(v).strip()}):
                add(kind, v, [int(x) for x, w in zip(ln, vals) if w == v])
        cod = [change_codon(v) for v in d["rec_change"]]
        for v in sorted({f"{c[0]}{c[1]}" for c in cod if c is not None}):
            add(5, v, [int(x) for x, c in zip(ln, cod) if c is not None and f"{c[0]}{c[1]}" == v])
        if with_suite_lists and g in SUITE_HOTSPOTS:
            h = SUITE_HOTSPOTS[g]
            val = ";".join(list(h["changes"]) + list(h["missense_codons"]))
            add(7, val, [int(x) for x, c in zip(ln, d["rec_change"]) if _hotspot_hit(g, c)], SUITE_HOTSPOT_SOURCE)
    rows.sort(key=lambda r: (len(r[4]), len(r[5]), tuple(r[4]), tuple(r[5]), r[1], r[2], r[0]))
    units = {}
    for r in rows:
        units.setdefault((tuple(r[4]), tuple(r[5])), len(units))
    gu = np.array([units[(tuple(r[4]), tuple(r[5]))] for r in rows], dtype=np.int32)
    n = len(rows)
    df = pd.DataFrame({
        "geno_def": np.arange(n, dtype=np.int32), "def_tie": gu, "geno_unit": gu,
        "gene_text": pd.Series([r[0] for r in rows], dtype=object),
        "cols": pd.Series([np.asarray(r[7], dtype=np.int32) for r in rows], dtype=object),
        "kind": np.array([r[1] for r in rows], dtype=np.int8),
        "value_text": pd.Series([r[2] for r in rows], dtype=object),
        "source": pd.Series([r[3] for r in rows], dtype=object),
        "n_alt": np.array([len(r[4]) for r in rows], dtype=np.int16),
        "n_cmp": np.array([len(r[5]) for r in rows], dtype=np.int16),
        "n_neither": np.array([len(r[6]) for r in rows], dtype=np.int16),
        "alt_lines": pd.Series([np.asarray(r[4], dtype=np.int32) for r in rows], dtype=object),
        "cmp_lines": pd.Series([np.asarray(r[5], dtype=np.int32) for r in rows], dtype=object)})
    return df


def _ind(lines, L):
    v = np.zeros(L, dtype=bool)
    if len(lines):
        v[np.asarray(lines, dtype=np.int64)] = True
    return v


def phi(a1, a0, b1, b0, min_lines=2) -> float:
    """phi of the indicator 'side 1' of two partitions over the lines both compare (a1 | a0) & (b1 | b0); NaN with
    fewer than min_lines such lines or a zero margin."""
    both = (a1 | a0) & (b1 | b0)
    n = int(both.sum())
    if n < max(2, min_lines):
        return float("nan")
    x, y = a1[both], b1[both]
    n11 = float((x & y).sum())
    n10 = float((x & ~y).sum())
    n01 = float((~x & y).sum())
    n00 = float((~x & ~y).sum())
    den = (n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00)
    if den <= 0:
        return float("nan")
    return (n11 * n00 - n10 * n01) / math.sqrt(den)


def phi_vec(x1, x0, Y1, Y0, min_lines=2) -> np.ndarray:
    """phi of partition (x1 vs x0) with each row partition (Y1[r] vs Y0[r]) over the lines both compare (the same
    numbers as phi, vectorised); NaN with fewer than min_lines such lines or a zero margin."""
    x1 = np.asarray(x1, dtype=np.float64)
    x0 = np.asarray(x0, dtype=np.float64)
    Y1 = np.asarray(Y1, dtype=np.float64).reshape(-1, x1.size)
    Y0 = np.asarray(Y0, dtype=np.float64).reshape(-1, x1.size)
    n11, n10 = Y1 @ x1, Y0 @ x1
    n01, n00 = Y1 @ x0, Y0 @ x0
    n = n11 + n10 + n01 + n00
    den = (n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = (n11 * n00 - n10 * n01) / np.sqrt(den)
    r[(n < max(2, min_lines)) | ~(den > 0)] = np.nan
    return r


def cooccurrence(defs: pd.DataFrame, L: int) -> dict:
    """max_jaccard_other, max_jaccard_def, n_tied_jaccard, min_phi_other, min_phi_def, n_tied_phi (3.4)."""
    n = len(defs)
    k0 = np.flatnonzero(defs["kind"].to_numpy() == 0)
    genes = defs["gene_text"].to_numpy(object)
    A = np.array([_ind(a, L) for a in defs["alt_lines"]], dtype=bool).reshape(n, L)
    C = np.array([_ind(c, L) for c in defs["cmp_lines"]], dtype=bool).reshape(n, L)
    mj = np.full(n, np.nan, dtype=np.float32)
    mjd = np.full(n, -1, dtype=np.int32)
    ntj = np.zeros(n, dtype=np.int16)
    mp = np.full(n, np.nan, dtype=np.float32)
    mpd = np.full(n, -1, dtype=np.int32)
    ntp = np.zeros(n, dtype=np.int16)
    for i in range(n):
        others = k0[genes[k0] != genes[i]]
        if not others.size:
            continue
        inter = (A[others] & A[i]).sum(axis=1).astype(np.float64)
        union = (A[others] | A[i]).sum(axis=1).astype(np.float64)
        with np.errstate(invalid="ignore", divide="ignore"):
            jac = np.where(union > 0, inter / union, np.nan)
        if np.isfinite(jac).any():
            best = np.nanmax(jac)
            at = others[jac == best]
            mj[i], mjd[i], ntj[i] = best, int(at.min()), at.size
        ph = phi_vec(A[i], C[i], A[others], C[others], ANTI_MIN_LINES)
        if np.isfinite(ph).any():
            low = np.nanmin(ph)
            at = others[ph == low]
            mp[i], mpd[i], ntp[i] = low, int(at.min()), at.size
    return {"max_jaccard_other": mj, "max_jaccard_def": mjd, "n_tied_jaccard": ntj, "min_phi_other": mp,
            "min_phi_def": mpd, "n_tied_phi": ntp}


def token_shares(defs, side):
    """x_low_alt, x_kept_cmp per token of cols (3.4): share of alt lines with side == 1, of cmp lines with side != 1
    (NaN for an empty side or without comparisons' side array)."""
    lo, ke = [], []
    for cols, alt, cmp_ in zip(defs["cols"], defs["alt_lines"], defs["cmp_lines"]):
        cols = np.asarray(cols, dtype=np.int64)
        if side is None or not cols.size:
            lo.append(np.full(cols.size, np.nan, dtype=np.float32))
            ke.append(np.full(cols.size, np.nan, dtype=np.float32))
            continue
        a, c = np.asarray(alt, dtype=np.int64), np.asarray(cmp_, dtype=np.int64)
        s = side[cols]
        with np.errstate(invalid="ignore", divide="ignore"):
            lo.append(((s[:, a] == 1).mean(axis=1) if a.size else np.full(cols.size, np.nan)).astype(np.float32))
            ke.append(((s[:, c] != 1).mean(axis=1) if c.size else np.full(cols.size, np.nan)).astype(np.float32))
    return lo, ke


# ----------------------------------------------------------------------------- 3.5 units and pseudo units
def units(defs: pd.DataFrame) -> pd.DataFrame:
    """Definition units (unit_class 0): the distinct (alt, cmp) pairs of the definitions, in definition order (which
    is the unit order of 3.5: n_alt, n_cmp, alt keys, cmp keys)."""
    first = defs.drop_duplicates("geno_unit").sort_values("geno_unit")
    n_defs = defs.groupby("geno_unit").size().reindex(first["geno_unit"]).to_numpy(np.int16)
    n = len(first)
    return pd.DataFrame({
        "geno_unit": first["geno_unit"].to_numpy(np.int32), "unit_class": np.zeros(n, dtype=np.int8),
        "n_alt": first["n_alt"].to_numpy(np.int16), "n_cmp": first["n_cmp"].to_numpy(np.int16),
        "alt_lines": pd.Series(list(first["alt_lines"]), dtype=object),
        "cmp_lines": pd.Series(list(first["cmp_lines"]), dtype=object),
        "testable": (first["n_alt"].to_numpy() >= 2) & (first["n_cmp"].to_numpy() >= 2),
        "n_defs": n_defs, "first_def": first["geno_def"].to_numpy(np.int32),
        "pseudo_draw": np.full(n, -1, dtype=np.int16), "accepted": np.zeros(n, dtype=bool),
        "max_abs_phi": np.full(n, np.nan, dtype=np.float32)})


def pseudo_units(units: pd.DataFrame, csets: pd.DataFrame, L: int, recorded=None) -> pd.DataFrame:
    """Pseudo units (unit_class 1; 3.5): for i in 0..N_PSEUDO-1 the sizes of testable definition unit i mod
    n_testable; draws rng.permutation(recorded lines) with rng = default_rng(label_free_seed("genotype.pseudo", L,
    n_testable, i)); alt = first n_alt, cmp = next n_cmp; the first draw with abs(phi) < PSEUDO_PHI to every testable
    definition unit and < PSEUDO_PHI_CSET to every low-count set with both sides >= PSEUDO_CSET_SIDE is used, else
    the draw with the smallest max abs(phi). No testable definition unit: no pseudo unit."""
    t = units[units["testable"].to_numpy(dtype=bool)]
    n_t = len(t)
    cols = ["geno_unit", "unit_class", "n_alt", "n_cmp", "alt_lines", "cmp_lines", "testable", "n_defs", "first_def",
            "pseudo_draw", "accepted", "max_abs_phi"]
    if not n_t:
        return pd.DataFrame({c: pd.Series([], dtype=units[c].dtype) for c in cols})
    if recorded is None:
        rec = np.unique(np.concatenate([np.concatenate([a, c]) for a, c in zip(units["alt_lines"],
                                                                               units["cmp_lines"])]))
    else:
        rec = np.flatnonzero(np.asarray(recorded, dtype=bool))
    rec = np.sort(rec.astype(np.int64))
    TA1 = np.array([_ind(a, L) for a in t["alt_lines"]], dtype=bool).reshape(-1, L)
    TA0 = np.array([_ind(c, L) for c in t["cmp_lines"]], dtype=bool).reshape(-1, L)
    CS1, CS0 = [], []
    if csets is not None and len(csets):
        k = csets[csets["set_kind"].to_numpy() == 0]
        for lo, ot in zip(k["lines_low"], k["lines_other"]):
            if len(lo) >= PSEUDO_CSET_SIDE and len(ot) >= PSEUDO_CSET_SIDE:
                CS1.append(_ind(lo, L))
                CS0.append(_ind(ot, L))
    CS1 = np.array(CS1, dtype=bool).reshape(-1, L)
    CS0 = np.array(CS0, dtype=bool).reshape(-1, L)
    rows = []
    for i in range(N_PSEUDO):
        r = t.iloc[i % n_t]
        na, nc = int(r["n_alt"]), int(r["n_cmp"])
        rng = np.random.default_rng(keys.label_free_seed("genotype.pseudo", L, n_t, i))
        best = None
        for dr in range(PSEUDO_DRAWS):
            perm = rng.permutation(rec)
            a, c = np.sort(perm[:na]), np.sort(perm[na:na + nc])
            ia, ic = _ind(a, L), _ind(c, L)
            p1 = np.abs(phi_vec(ia, ic, TA1, TA0))
            p2 = np.abs(phi_vec(ia, ic, CS1, CS0)) if CS1.shape[0] else np.zeros(0)
            f1, f2 = p1[np.isfinite(p1)], p2[np.isfinite(p2)]
            mx = float(max(f1.max(initial=0.0), f2.max(initial=0.0)))
            ok = bool(np.all(f1 < PSEUDO_PHI) and np.all(f2 < PSEUDO_PHI_CSET))
            if best is None or mx < best[3]:
                best = (a, c, dr, mx, ok)
            if ok:
                best = (a, c, dr, mx, True)
                break
        a, c, dr, mx, ok = best
        rows.append((i, a, c, dr, ok, mx))
    rows.sort(key=lambda x: (len(x[1]), len(x[2]), tuple(x[1].tolist()), tuple(x[2].tolist()), x[0]))
    n = len(rows)
    return pd.DataFrame({
        "geno_unit": np.zeros(n, dtype=np.int32), "unit_class": np.ones(n, dtype=np.int8),
        "n_alt": np.array([len(x[1]) for x in rows], dtype=np.int16),
        "n_cmp": np.array([len(x[2]) for x in rows], dtype=np.int16),
        "alt_lines": pd.Series([x[1].astype(np.int32) for x in rows], dtype=object),
        "cmp_lines": pd.Series([x[2].astype(np.int32) for x in rows], dtype=object),
        "testable": np.array([len(x[1]) >= 2 and len(x[2]) >= 2 for x in rows], dtype=bool),
        "n_defs": np.zeros(n, dtype=np.int16), "first_def": np.full(n, -1, dtype=np.int32),
        "pseudo_draw": np.array([x[3] for x in rows], dtype=np.int16),
        "accepted": np.array([x[4] for x in rows], dtype=bool),
        "max_abs_phi": np.array([x[5] for x in rows], dtype=np.float32)})


def _cset_jaccard(alt, csets, L):
    """(cset_best, cset_best_jaccard, cset_n_tied, n_csets_jaccard_ge) of one alt side against the low sides of the
    comparisons low-count sets."""
    if csets is None or not len(csets):
        return -1, np.nan, 0, 0
    a = _ind(alt, L)
    best, bj, nt, nge = -1, np.nan, 0, 0
    jac = []
    for cs, lo in zip(csets["cset"].to_numpy(np.int64), csets["lines_low"]):
        b = _ind(lo, L)
        u = int((a | b).sum())
        j = float((a & b).sum()) / u if u else np.nan
        jac.append((cs, j))
    vals = np.array([j for _c, j in jac], dtype=np.float64)
    if np.isfinite(vals).any():
        bj = float(np.nanmax(vals))
        at = [c for c, j in jac if j == bj]
        best, nt = int(min(at)), len(at)
    nge = int(np.sum(vals >= _jaccard_co()))
    return best, bj, nt, nge


_READ_PARAMS = {}


def _jaccard_co():
    return float(_READ_PARAMS.get("JACCARD_CO", np.nan))


def read_parameters(out) -> dict:
    """JACCARD_CO, PERMS (comparisons/info.json) and Q_CUT (atlas/effects/info.json): the run's values (contract
    5.9; no copy)."""
    ci = common.read_json(_p(out, INPUTS["comparisons_info"])) or {}
    ei = common.read_json(_p(out, INPUTS["effects_info"])) or {}
    cp, ep = ci.get("parameters") or {}, ei.get("parameters") or {}
    return {"JACCARD_CO": cp.get("JACCARD_CO"), "PERMS": cp.get("PERMS"), "Q_CUT": ep.get("Q_CUT")}


# ----------------------------------------------------------------------------- 3.6 tests
def strata_codes(lines: pd.DataFrame, L: int) -> np.ndarray:
    """One stratum code per line: its organ code, or L + line for a line without one."""
    oc = lines["organ_code"].to_numpy(np.int64)
    return np.where(oc >= 0, oc, L + np.arange(L, dtype=np.int64))


def _arrays_spec(kind):
    from ..schema_parts import validate_genotype as P
    return P.ARRAY_UNITS[kind]


def _run_tests(out, U, strata, G, D, info) -> None:
    """The test arrays of 3.6, block by block of GENO_BLOCK_UNITS units (unit order), then the q values per family."""
    from .. import comparisons
    Ug = len(U)
    shapes = {k: (Ug, G if k in GENE_KINDS else D) for k in KINDS}
    names = {k: _arrays_spec(k) for k in KINDS}
    alt = list(U["alt_lines"])
    cmp_ = list(U["cmp_lines"])
    t_phase = time.time()
    writers = {}
    stack = []
    cctx = None             # the comparisons arrays, read once per run (comparisons.test_context; 4.3)
    try:
        for k in KINDS:
            for nm in names[k]:
                dt = np.int16 if nm in ("n_alt_used", "n_cmp_used") else (bool if nm == "own_used" else np.float32)
                cm = common.open_array(out, f"{GT}/{k}/{nm}.npy", shapes[k], dt, blocks=True)
                writers[(k, nm)] = cm.__enter__()
                stack.append(cm)
        fill = {nm: (0 if nm in ("n_alt_used", "n_cmp_used") else (False if nm == "own_used" else np.nan))
                for k in KINDS for nm in names[k]}
        for b0 in range(0, Ug, GENO_BLOCK_UNITS):
            b1 = min(Ug, b0 + GENO_BLOCK_UNITS)
            idx = [u for u in range(b0, b1) if len(alt[u]) >= 1 and len(cmp_[u]) >= 1]
            blocks = {(k, nm): np.full((b1 - b0, shapes[k][1]), fill[nm],
                                       dtype=writers[(k, nm)].dtype) for k in KINDS for nm in names[k]}
            if idx:
                groups = [(np.asarray(alt[u], np.int64), np.asarray(cmp_[u], np.int64)) for u in idx]
                tg = {"response": np.arange(G), "baseline": np.arange(G)}
                if cctx is None:
                    cctx = comparisons.test_context(out)
                r0 = comparisons.test_groups(out, groups, kinds=KINDS, targets=tg, strata=None, seed_parts=(1,),
                                             ctx=cctx)
                r1 = comparisons.test_groups(out, groups, kinds=KINDS, targets=tg, strata=strata, seed_parts=(2,),
                                             ctx=cctx)
                for k in KINDS:
                    tcol = "target" if k in GENE_KINDS else "dd"
                    _scatter(blocks, k, names[k], r0[k], r1[k], idx, b0, tcol)
                del r0, r1
            for (k, nm), blk in blocks.items():
                writers[(k, nm)][b0:b1, :] = blk
            del blocks
        for cm in reversed(stack):
            cm.__exit__(None, None, None)
        stack = []
    except BaseException as e:
        for cm in reversed(stack):
            cm.__exit__(type(e), e, e.__traceback__)
        raise
    info["phase_minutes"]["tests"] = round((time.time() - t_phase) / 60.0, 3)


_DIRECT = {"D": "D", "D_uncorrected": "D_uncorrected", "n_alt_used": "n_low_used", "n_cmp_used": "n_other_used",
           "T": "T", "T_unscaled": "T_unscaled", "log10_p": "log10_p", "log10_p_unscaled": "log10_p_unscaled",
           "log10_p_pooled": "log10_p_pooled", "log10_p_empirical": "log10_p_empirical",
           "log10_p_own": "log10_p_own", "own_used": "own_used", "log10_n_arr": "log10_n_arr",
           "T_uncorrected": "T_uncorrected", "log10_p_uncorrected": "log10_p_uncorrected"}
_STRAT = {"T_strat": "T", "log10_p_strat": "log10_p", "log10_n_arr_strat": "log10_n_arr"}


def _scatter(blocks, kind, names, df0, df1, idx, b0, tcol):
    for gi, u in enumerate(idx):
        d0 = df0[df0["group"].to_numpy() == gi]
        d1 = df1[df1["group"].to_numpy() == gi]
        t0 = d0[tcol].to_numpy(np.int64)
        t1 = d1[tcol].to_numpy(np.int64)
        for nm in names:
            blk = blocks[(kind, nm)]
            if nm in _DIRECT and _DIRECT[nm] in d0:
                v = d0[_DIRECT[nm]].to_numpy()
                if blk.dtype == np.int16:
                    v = np.nan_to_num(v.astype(np.float64), nan=0.0).astype(np.int16)
                blk[u - b0, t0] = v.astype(blk.dtype)
            elif nm in _STRAT and _STRAT[nm] in d1:
                blk[u - b0, t1] = d1[_STRAT[nm]].to_numpy().astype(blk.dtype)


def _q_families(out, U, info) -> dict:
    """log10_q (per kind and family), log10_q_unit (per unit row), log10_q_strat and log10_q_uncorrected (per family);
    returns {kind: n_q_lt per unit, kind_strat: ...} with the run's Q_CUT."""
    t_phase = time.time()
    fam = U["unit_class"].to_numpy(np.int64)
    qcut = _READ_PARAMS.get("Q_CUT")
    lcut = math.log10(float(qcut)) if qcut else np.nan
    res = {}
    for k in KINDS:
        names = _arrays_spec(k)
        pairs = [("log10_p", "log10_q")] + ([("log10_p_uncorrected", "log10_q_uncorrected")]
                                            if "log10_q_uncorrected" in names else []) + [("log10_p_strat",
                                                                                         "log10_q_strat")]
        for pn, qn in pairs:
            # held at once (4.3 phase Q): P (float64), Q (float32, the file's dtype) and the BH copies of one family;
            # a family's rows are a slice of P when they are contiguous (no copy)
            P = _load(out, f"{GT}/{k}/{pn}.npy").astype(np.float64)
            Q = np.full(P.shape, np.nan, dtype=np.float32)
            n_lt = np.zeros(P.shape[0], dtype=np.int32)
            for f in (0, 1):
                rows = np.flatnonzero(fam == f)
                if rows.size:
                    sel = slice(int(rows[0]), int(rows[-1]) + 1) if int(rows[-1] - rows[0]) + 1 == rows.size else rows
                    qf = common.bh_log10(P[sel].reshape(-1)).reshape(rows.size, P.shape[1])
                    with np.errstate(invalid="ignore"):
                        n_lt[sel] = (qf < lcut).sum(axis=1)          # counted on the float64 q
                    Q[sel] = qf
                    del qf
            common.write_array(Q, out, f"{GT}/{k}/{qn}.npy")
            if qn == "log10_q":
                Qu = np.full(P.shape, np.nan, dtype=np.float32)
                for u in range(P.shape[0]):
                    Qu[u] = common.bh_log10(P[u])
                common.write_array(Qu, out, f"{GT}/{k}/log10_q_unit.npy")
                del Qu
            if qn in ("log10_q", "log10_q_strat"):
                res[k if qn == "log10_q" else f"{k}_strat"] = n_lt
            del P, Q
    info["phase_minutes"]["q"] = round((time.time() - t_phase) / 60.0, 3)
    return res


def write(df, out, rel, row_group_rows=None) -> None:
    """common.write_table with the columns in the order of the file's FileSpec."""
    spec = schema.spec_for(rel)
    df = df[[c.name for c in spec.columns if c.name in df.columns]]
    common.write_table(df, out, rel, row_group_rows)


def _load(out, rel):
    m = np.load(_p(out, rel), mmap_mode="r")
    try:
        return np.array(m)
    finally:
        common.close_memmap(m)
        del m


# ----------------------------------------------------------------------------- 3.7 organ tables
def _logsf_hyper(k, N, K, n):
    from scipy.stats import hypergeom
    if k <= 0 or N <= 0:
        return 0.0
    return float(hypergeom.logsf(k - 1, N, K, n) / math.log(10.0))


def _chi2(side, org):
    """chi-square statistic of the 2 x Q' table side x organ (organs with a line); NaN when a margin is 0."""
    q = np.unique(org)
    if q.size < 2 or side.all() or not side.any():
        return np.nan
    obs = np.array([[np.sum(side & (org == o)), np.sum(~side & (org == o))] for o in q], dtype=np.float64)
    tot = obs.sum()
    exp = obs.sum(axis=1, keepdims=True) * obs.sum(axis=0, keepdims=True) / tot
    with np.errstate(invalid="ignore", divide="ignore"):
        return float(np.nansum((obs - exp) ** 2 / np.where(exp > 0, exp, np.nan)))


def _chi2_rows(S, org):
    """_chi2 of every row of the bool matrix S (permuted sides) against the same organs."""
    q = np.unique(org)
    oh = (org[:, None] == q[None, :]).astype(np.float64)
    a = S.astype(np.float64) @ oh
    b = oh.sum(axis=0)[None, :] - a
    obs = np.stack([a, b], axis=2)
    tot = float(org.size)
    exp = obs.sum(axis=2, keepdims=True) * obs.sum(axis=1, keepdims=True) / tot
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.nansum((obs - exp) ** 2 / np.where(exp > 0, exp, np.nan), axis=(1, 2))


def organ_group_rows(kind, group, side_lines, other_lines, ocode, Q):
    """The Q rows of one group (3.7)."""
    gl = np.union1d(np.asarray(side_lines, np.int64), np.asarray(other_lines, np.int64))
    known = gl[ocode[gl] >= 0]
    sk = np.isin(known, np.asarray(side_lines, np.int64))
    org = ocode[known]
    n_known, n_side = int(known.size), int(sk.sum())
    chi = _chi2(sk, org) if n_known else np.nan
    lp_chi = np.nan
    if np.isfinite(chi):
        rng = np.random.default_rng(keys.label_free_seed("genotype.organ_chi2", int(kind), int(group), n_side,
                                                         n_known - n_side))
        perm = rng.permuted(np.broadcast_to(sk, (ORGAN_PERMS, sk.size)).copy(), axis=1)
        cnt = int(np.sum(_chi2_rows(perm, org) >= chi - 1e-12))
        lp_chi = math.log10((1 + cnt) / (1 + ORGAN_PERMS))
    rows = []
    for o in range(Q):
        k = int(np.sum(sk & (org == o)))
        b = int(np.sum(org == o))
        exp = n_side * b / n_known if n_known else np.nan
        rows.append((kind, group, o, k, n_side, b, n_known, exp, _logsf_hyper(k, n_known, b, n_side)
                     if n_known else np.nan, chi, lp_chi))
    return rows


def organ_groups(out, U, csets, ocode, Q, info):
    t_phase = time.time()
    cols = ["group_kind", "group", "organ", "k", "n_side", "b", "n_known", "expected", "log10_p", "chi2",
            "log10_p_chi2"]
    frames = []
    for kind, it in ((0, zip(U["geno_unit"], U["alt_lines"], U["cmp_lines"])),
                     (1, zip(csets["cset"], csets["lines_low"], csets["lines_other"]) if csets is not None else [])):
        rows = []
        for g, a, b in it:
            rows += organ_group_rows(kind, int(g), a, b, ocode, Q)
        df = pd.DataFrame(rows, columns=cols)
        if len(df):
            lp = df["log10_p"].to_numpy(np.float64)
            df["log10_q"] = common.bh_log10(lp)
        else:
            df["log10_q"] = np.zeros(0)
        frames.append(df)
    dt = {"group_kind": np.int8, "group": np.int32, "organ": np.int16, "k": np.int16, "n_side": np.int16,
          "b": np.int16, "n_known": np.int16, "expected": np.float32, "log10_p": np.float32, "log10_q": np.float32,
          "chi2": np.float32, "log10_p_chi2": np.float32}
    order = ["group_kind", "group", "organ", "k", "n_side", "b", "n_known", "expected", "log10_p", "log10_q", "chi2",
             "log10_p_chi2"]
    with common.PartWriter(out, f"{GT}/organ_groups.parquet", "group_kind") as w:
        for df in frames:
            if len(df):
                w.write(df[order].astype(dt).reset_index(drop=True))
    info["rows"]["organ_groups"] = int(sum(len(f) for f in frames))
    info["phase_minutes"]["organ_groups"] = round((time.time() - t_phase) / 60.0, 3)


def cset_records(rec, lines, csets) -> pd.DataFrame:
    """cset_records.parquet (3.7): per low-count set the side lines with metadata and with a record of one of the
    set's genes, also by variant type."""
    recorded = lines["recorded"].to_numpy(bool)
    j = rec[rec["line"] >= 0]
    jl = j["line"].to_numpy(np.int64)
    jvt = j["rec_variant_type"].to_numpy(object)
    by_tok = {}
    for i, c in enumerate(j["cols"]):
        for x in np.asarray(c).tolist():
            by_tok.setdefault(int(x), []).append(i)
    out = []
    for cs, lo, ot, genes in zip(csets["cset"], csets["lines_low"], csets["lines_other"], csets["genes"]):
        hit = np.zeros(len(j), dtype=bool)
        for x in np.asarray(genes).tolist():
            hit[by_tok.get(int(x), [])] = True
        lo, ot = np.asarray(lo, np.int64), np.asarray(ot, np.int64)
        hl = jl[hit]
        vts = sorted({str(v) for v, h, ln in zip(jvt, hit, jl) if h and (ln in set(lo.tolist())
                                                                       or ln in set(ot.tolist()))})
        by_lo = [len({int(x) for x, v in zip(hl, jvt[hit]) if v == t and x in set(lo.tolist())}) for t in vts]
        by_ot = [len({int(x) for x, v in zip(hl, jvt[hit]) if v == t and x in set(ot.tolist())}) for t in vts]
        out.append((int(cs), int(recorded[lo].sum()) if lo.size else 0, int(recorded[ot].sum()) if ot.size else 0,
                    len(set(hl.tolist()) & set(lo.tolist())), len(set(hl.tolist()) & set(ot.tolist())), vts, by_lo,
                    by_ot))
    return pd.DataFrame({
        "cset": np.array([r[0] for r in out], dtype=np.int32),
        "n_low_recorded": np.array([r[1] for r in out], dtype=np.int16),
        "n_other_recorded": np.array([r[2] for r in out], dtype=np.int16),
        "n_low_gene_record": np.array([r[3] for r in out], dtype=np.int16),
        "n_other_gene_record": np.array([r[4] for r in out], dtype=np.int16),
        "variant_types": pd.Series([list(r[5]) for r in out], dtype=object),
        "n_low_gene_record_by_type": pd.Series([np.asarray(r[6], dtype=np.int32) for r in out], dtype=object),
        "n_other_gene_record_by_type": pd.Series([np.asarray(r[7], dtype=np.int32) for r in out], dtype=object)})


def mann_whitney(x, y) -> tuple[float, float]:
    """(auroc, log10_p two-sided): auroc of x against y with average ranks (ties 1/2), the Mann-Whitney normal
    statistic with the tie-corrected variance; NaN with an empty side."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    n1, n2 = x.size, y.size
    if not n1 or not n2:
        return np.nan, np.nan
    from scipy.stats import rankdata
    allv = np.concatenate([x, y])
    r = rankdata(allv)
    u = r[:n1].sum() - n1 * (n1 + 1) / 2.0
    au = u / (n1 * n2)
    N = n1 + n2
    _, cnt = np.unique(allv, return_counts=True)
    tie = float(np.sum(cnt.astype(np.float64) ** 3 - cnt))
    var = n1 * n2 / 12.0 * ((N + 1) - tie / (N * (N - 1))) if N > 1 else 0.0
    if var <= 0:
        return float(au), np.nan
    z = (u - n1 * n2 / 2.0) / math.sqrt(var)
    return float(au), float(common.log10_p_from_z(np.array([z]))[0])


def organ_dd(out, lines, Q, D, info) -> pd.DataFrame:
    """organ_dd.parquet (3.7): per (dd, organ) sel_z of the organ's measured lines against the other measured lines
    with an organ code (Mann-Whitney), and the same on sel_z_unscaled."""
    t_phase = time.time()
    ocode = lines["organ_code"].to_numpy(np.int64)
    rows = []
    if _exists(out, INPUTS["drug_line_response"]) and Q:
        dl = pd.read_parquet(_p(out, INPUTS["drug_line_response"]),
                             columns=["dd", "line", "sel_z", "sel_z_unscaled", "measured"])
        dl = dl[dl["measured"].to_numpy(bool)]
        for dd, d in dl.groupby("dd", sort=True):
            ln = d["line"].to_numpy(np.int64)
            oc = ocode[ln]
            for o in range(Q):
                r = [int(dd), o]
                for col in ("sel_z", "sel_z_unscaled"):
                    v = d[col].to_numpy(np.float64)
                    ok = np.isfinite(v) & (oc >= 0)
                    a, b = v[ok & (oc == o)], v[ok & (oc != o)]
                    au, lp = mann_whitney(a, b)
                    if col == "sel_z":
                        r += [a.size, b.size]
                    r += [au, lp]
                rows.append(r)
    else:
        info["inputs_missing"].append({"path": INPUTS["drug_line_response"], "units": [f"{GT}/organ_dd.parquet"]})
    df = pd.DataFrame(rows, columns=["dd", "organ", "n_organ", "n_other", "auroc_sel_z", "log10_p",
                                     "auroc_sel_z_unscaled", "log10_p_unscaled"])
    df["log10_q"] = common.bh_log10(df["log10_p"].to_numpy(np.float64)) if len(df) else np.zeros(0)
    df["log10_q_unscaled"] = common.bh_log10(df["log10_p_unscaled"].to_numpy(np.float64)) if len(df) else np.zeros(0)
    df = df[["dd", "organ", "n_organ", "n_other", "auroc_sel_z", "log10_p", "log10_q", "auroc_sel_z_unscaled",
             "log10_p_unscaled", "log10_q_unscaled"]]
    df = df.astype({"dd": np.int32, "organ": np.int16, "n_organ": np.int16, "n_other": np.int16,
                    "auroc_sel_z": np.float32, "log10_p": np.float32, "log10_q": np.float32,
                    "auroc_sel_z_unscaled": np.float32, "log10_p_unscaled": np.float32,
                    "log10_q_unscaled": np.float32})
    info["phase_minutes"]["organ_dd"] = round((time.time() - t_phase) / 60.0, 3)
    return df


# ----------------------------------------------------------------------------- 3.9 flags (computed after the files)
def flag_lines(out, lines) -> dict:
    """G1 line_gene_records_ge from lines.parquet n_genes_recorded; returns {id: final mask}."""
    fid = "line_gene_records_ge"
    n_min = flags.threshold(fid, "n_min")
    n = lines["n_genes_recorded"].to_numpy(np.int64)
    m = flags.write(out, fid, n >= n_min, fields={"n_genes_recorded": n.astype(np.int16)})
    th = {k: v for k, v in flags.thresholds_in_effect("xref").items()
          if flags.entry(k).part == "validate-genotype"}
    return {fid: m, "_thresholds": th}


def flag_units(out, U, line_mask) -> tuple[dict, np.ndarray, np.ndarray]:
    """G2 geno_unit_heavy_lines_ratio_ge: the unit's alt and cmp lines with the line flag set (final mask);
    returns ({id: mask}, n_alt_heavy, n_cmp_heavy)."""
    fid = "geno_unit_heavy_lines_ratio_ge"
    k_min, ratio = flags.threshold(fid, "k_min"), flags.threshold(fid, "ratio_min")
    ha = np.array([int(line_mask[np.asarray(a, np.int64)].sum()) for a in U["alt_lines"]], dtype=np.int64)
    hc = np.array([int(line_mask[np.asarray(c, np.int64)].sum()) for c in U["cmp_lines"]], dtype=np.int64)
    na = U["n_alt"].to_numpy(np.float64)
    nc = U["n_cmp"].to_numpy(np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        comp = (ha >= k_min) & (ha / na >= ratio * hc / nc)
    m = flags.write(out, fid, np.nan_to_num(comp, nan=0).astype(bool),
                    fields={"n_alt_heavy": ha.astype(np.int16), "n_alt": na.astype(np.int16),
                            "n_cmp_heavy": hc.astype(np.int16), "n_cmp": nc.astype(np.int16)})
    return {fid: m}, ha, hc


def flag_definitions(out, defs, line_mask) -> tuple[dict, np.ndarray, np.ndarray]:
    """G3, G4, G5 from definitions.parquet values; returns ({id: mask}, n_alt_heavy, n_cmp_heavy)."""
    res = {}
    fid = "geno_def_other_gene_jaccard_ge"
    jmin = flags.threshold(fid, "jaccard_min")
    v = defs["max_jaccard_other"].to_numpy(np.float64)
    with np.errstate(invalid="ignore"):
        res[fid] = flags.write(out, fid, v >= jmin, fields={"max_jaccard_other": v.astype(np.float32),
                                                             "max_jaccard_def": defs["max_jaccard_def"].to_numpy(
                                                                 np.int32)})
    fid = "geno_def_other_gene_phi_le"
    pmax = flags.threshold(fid, "phi_max")
    v = defs["min_phi_other"].to_numpy(np.float64)
    with np.errstate(invalid="ignore"):
        res[fid] = flags.write(out, fid, v <= pmax, fields={"min_phi_other": v.astype(np.float32),
                                                             "min_phi_def": defs["min_phi_def"].to_numpy(np.int32)})
    fid = "geno_def_gene_low_in_alt_share_ge"
    lmin, kmin = flags.threshold(fid, "low_min"), flags.threshold(fid, "kept_min")
    n = len(defs)
    comp = np.zeros(n, dtype=bool)
    fc = np.full(n, -1, dtype=np.int32)
    fl = np.full(n, np.nan, dtype=np.float32)
    fk = np.full(n, np.nan, dtype=np.float32)
    for i, (cols, lo, ke) in enumerate(zip(defs["cols"], defs["x_low_alt"], defs["x_kept_cmp"])):
        cols, lo, ke = np.asarray(cols), np.asarray(lo, np.float64), np.asarray(ke, np.float64)
        with np.errstate(invalid="ignore"):
            ok = (lo >= lmin) & (ke >= kmin)
        if ok.any():
            j = np.flatnonzero(ok)
            j = j[np.argmax(lo[j])]
            comp[i], fc[i], fl[i], fk[i] = True, int(cols[j]), lo[j], ke[j]
        elif cols.size:
            j = int(np.nanargmax(np.where(np.isfinite(lo), lo, -1.0)))
            fc[i], fl[i], fk[i] = int(cols[j]), lo[j], ke[j]
    res[fid] = flags.write(out, fid, comp, fields={"col": fc, "x_low_alt": fl, "x_kept_cmp": fk})
    ha = np.array([int(line_mask[np.asarray(a, np.int64)].sum()) for a in defs["alt_lines"]], dtype=np.int64)
    hc = np.array([int(line_mask[np.asarray(c, np.int64)].sum()) for c in defs["cmp_lines"]], dtype=np.int64)
    return res, ha, hc


def write_flag_columns(out, lines, defs, U, fr) -> dict:
    """The flag-role columns of lines, definitions and units (flags.ids_column; n_alt_heavy, n_cmp_heavy), then the
    three tables; returns the tallies."""
    lines = lines.copy()
    defs = defs.copy()
    U = U.copy()
    lines["flags"] = flags.ids_column(fr["line"]) if fr["line"] else ""
    defs["flags"] = flags.ids_column(fr["def"]) if fr["def"] else ""
    defs["n_alt_heavy"], defs["n_cmp_heavy"] = fr["def_heavy"][0].astype(np.int16), fr["def_heavy"][1].astype(
        np.int16)
    U["flags"] = flags.ids_column(fr["unit"]) if fr["unit"] else ""
    U["n_alt_heavy"], U["n_cmp_heavy"] = fr["unit_heavy"][0].astype(np.int16), fr["unit_heavy"][1].astype(np.int16)
    for c, d in (("flags", lines), ("flags", defs), ("flags", U)):
        d[c] = pd.Series([str(x) for x in d[c]], dtype=object, index=d.index)
    write(lines, out, f"{GT}/lines.parquet")
    write(defs, out, f"{GT}/definitions.parquet")
    write(U, out, f"{GT}/units.parquet")
    tall = {}
    for grp in ("line", "def", "unit"):
        for fid, m in fr[grp].items():
            tall[fid] = int(np.asarray(m).sum())
    return tall


# ----------------------------------------------------------------------------- the part
def _empty_units():
    return pd.DataFrame({"geno_unit": pd.Series([], dtype=np.int32), "unit_class": pd.Series([], dtype=np.int8),
                         "n_alt": pd.Series([], dtype=np.int16), "n_cmp": pd.Series([], dtype=np.int16),
                         "alt_lines": pd.Series([], dtype=object), "cmp_lines": pd.Series([], dtype=object),
                         "testable": pd.Series([], dtype=bool), "n_defs": pd.Series([], dtype=np.int16),
                         "first_def": pd.Series([], dtype=np.int32), "pseudo_draw": pd.Series([], dtype=np.int16),
                         "accepted": pd.Series([], dtype=bool), "max_abs_phi": pd.Series([], dtype=np.float32)})


def _read_csets(out, info):
    if not _exists(out, INPUTS["line_sets"]):
        info["inputs_missing"].append({"path": INPUTS["line_sets"], "units": [
            f"{GT}/units.parquet:cset_best", f"{GT}/cset_records.parquet", f"{GT}/organ_groups.parquet"]})
        return None
    cs = pd.read_parquet(_p(out, INPUTS["line_sets"]), columns=["cset", "set_kind", "lines_low", "lines_other",
                                                                "genes"])
    return cs[cs["set_kind"].to_numpy() == 0].sort_values("cset").reset_index(drop=True)


def run_part(out: str, opts) -> dict:
    """Writes xref/genotype/* (3.2-3.9); returns the part's info block."""
    import sys
    t0 = time.time()
    info = info_base(PART, sys.modules[__name__], opts)
    info["inputs_missing"] = []
    info["phase_minutes"] = {}
    _READ_PARAMS.clear()
    _READ_PARAMS.update(read_parameters(out))
    suite = bool(getattr(opts, "with_suite_lists", False))
    kg = keys.read(out, "gene", ["col"])
    G = int(len(kg))
    kd = keys.read(out, "dd", ["dd"])
    D = int(len(kd))
    lines_k = _line_table(out)
    L = int(len(lines_k))
    # 3.1, 3.2
    t_phase = time.time()
    loc = locate_metadata(out, getattr(opts, "data", None))
    meta = read_metadata(loc) if loc["paths"] else None
    log(f"  genotype: metadata {loc['status']} ({len(loc['paths'])} file(s), "
        f"{0 if meta is None else len(meta):,} records)")
    idx = _symbol_index(out, info)
    rec = records_table(meta, lines_k, idx)
    write(rec, out, f"{GT}/records.parquet")
    lines, organs = lines_table(rec, L)
    Q = int(len(organs))
    write(organs, out, f"{GT}/organs.parquet")
    write(lines, out, f"{GT}/lines.parquet")
    side = None
    if _exists(out, INPUTS["side"]):
        side = _load(out, INPUTS["side"])
    else:
        info["inputs_missing"].append({"path": INPUTS["side"], "units": [f"{GT}/definitions.parquet:x_low_alt",
                                                                        f"{GT}/definitions.parquet:x_kept_cmp"]})
    csets = _read_csets(out, info)
    # 3.4
    defs = definitions(rec, lines["recorded"].to_numpy(bool), L, suite)
    co = cooccurrence(defs, L)
    for k, v in co.items():
        defs[k] = v
    lo, ke = token_shares(defs, side)
    defs["x_low_alt"] = pd.Series(lo, dtype=object)
    defs["x_kept_cmp"] = pd.Series(ke, dtype=object)
    defs["n_alt_organs"] = np.array([len({int(x) for x in lines["organ_code"].to_numpy()[np.asarray(a, np.int64)]
                                          if x >= 0}) for a in defs["alt_lines"]], dtype=np.int16)
    defs["n_alt_heavy"] = np.zeros(len(defs), dtype=np.int16)
    defs["n_cmp_heavy"] = np.zeros(len(defs), dtype=np.int16)
    defs["flags"] = pd.Series([""] * len(defs), dtype=object)
    info["phase_minutes"]["records_definitions"] = round((time.time() - t_phase) / 60.0, 3)
    # 3.5
    Ud = units(defs) if len(defs) else _empty_units()
    Up = pseudo_units(Ud, csets, L, lines["recorded"].to_numpy(bool)) if len(Ud) else _empty_units()
    U = pd.concat([Ud, Up], ignore_index=True) if len(Up) else Ud
    U["geno_unit"] = np.arange(len(U), dtype=np.int32)
    oc = lines["organ_code"].to_numpy(np.int64)
    strata = strata_codes(lines, L)
    U["n_strata"] = np.array([np.unique(strata[np.concatenate([np.asarray(a, np.int64), np.asarray(c, np.int64)])])
                              .size for a, c in zip(U["alt_lines"], U["cmp_lines"])], dtype=np.int16)
    U["n_alt_heavy"] = np.zeros(len(U), dtype=np.int16)
    U["n_cmp_heavy"] = np.zeros(len(U), dtype=np.int16)
    cj = [_cset_jaccard(a, csets, L) for a in U["alt_lines"]]
    U["cset_best"] = np.array([c[0] for c in cj], dtype=np.int32)
    U["cset_best_jaccard"] = np.array([c[1] for c in cj], dtype=np.float32)
    U["cset_n_tied"] = np.array([c[2] for c in cj], dtype=np.int16)
    U["n_csets_jaccard_ge"] = np.array([c[3] for c in cj], dtype=np.int32)
    # 3.6
    if _exists(out, INPUTS["side"]):
        _run_tests(out, U, strata, G, D, info)
        nq = _q_families(out, U, info)
    else:
        nq = {}
        _empty_arrays(out, len(U), G, D)
    for k in KINDS:
        for suf in ("", "_strat"):
            U[f"n_q_lt_{k}{suf}"] = nq.get(f"{k}{suf}", np.zeros(len(U), dtype=np.int32)).astype(np.int32)
    U["flags"] = pd.Series([""] * len(U), dtype=object)
    write(U, out, f"{GT}/units.parquet")
    write(defs, out, f"{GT}/definitions.parquet")
    # 3.7
    organ_groups(out, U, csets, oc, Q, info)
    write(cset_records(rec, lines, csets) if csets is not None else cset_records(
        rec, lines, pd.DataFrame({"cset": [], "lines_low": [], "lines_other": [], "genes": []})), out,
        f"{GT}/cset_records.parquet")
    write(organ_dd(out, lines, Q, D, info), out, f"{GT}/organ_dd.parquet")
    # 3.9
    fr = {"line": flag_lines(out, lines)}
    info["flag_thresholds"] = fr["line"].pop("_thresholds")
    lm = np.asarray(fr["line"]["line_gene_records_ge"], dtype=bool)
    fr["unit"], uha, uhc = flag_units(out, U, lm)
    fr["def"], dha, dhc = flag_definitions(out, defs, lm)
    fr["unit_heavy"], fr["def_heavy"] = (uha, uhc), (dha, dhc)
    tall = write_flag_columns(out, lines, defs, U, fr)
    info["flags"] = tall
    # info record (3.8)
    info["rows"].update({"records": len(rec), "lines": L, "organs": Q, "definitions": len(defs), "units": len(U),
                         "cset_records": 0 if csets is None else len(csets)})
    jm = rec["matched_by"].to_numpy()
    counts = {"records": int(len(rec)), "joined": int((rec["line"] >= 0).sum()),
              "matched_by_cellosaurus_id": int((jm == 1).sum()), "matched_by_cell_name": int((jm == 2).sum()),
              "matched_by_none": int((jm == 0).sum()), "recorded_lines": int(lines["recorded"].sum()),
              "genes": int(defs.loc[defs["kind"] == 0, "gene_text"].nunique()) if len(defs) else 0,
              "gene_texts_case_variants": _case_variants(defs),
              "definition_units": int(len(Ud)), "pseudo_units": int(len(Up)),
              "testable_units": int(U["testable"].sum()) if len(U) else 0,
              "pseudo_units_accepted": int(Up["accepted"].sum()) if len(Up) else 0,
              "metadata_files": int(len(loc["paths"])),
              "metadata_columns_not_read": int(loc.get("columns_not_read", 0))}
    for k in range(8):
        counts[f"definitions_kind_{k}"] = int((defs["kind"].to_numpy() == k).sum()) if len(defs) else 0
    counts.update({f"nan_{k}": v for k, v in _nan_counts(out, len(U), defs, U).items()})
    info["counts"] = counts
    from ..schema_parts import validate_genotype as P
    src = xref_registry.XREF_SOURCE_COLUMNS["cell_line"]
    info["parameters"].update({k: v for k, v in _READ_PARAMS.items()})
    info["parameters"]["source_columns"] = {f: f"cell_line:{i}" for i, f in enumerate(OUT_FIELDS[:len(src)])}
    del P
    info["inputs_used"] = {rel: ("ok" if _exists(out, rel) else "absent") for rel in INPUTS.values()}
    info["inputs_used"]["metadata"] = {"status": loc["status"], "paths": " | ".join(str(p) for p in loc["paths"]),
                                       "candidates": " | ".join(str(p) for p in loc["candidates"]),
                                       "error": loc["error"]}
    info["inputs_used"]["inputs_missing"] = " | ".join(f"{m['path']}: {';'.join(m['units'])}"
                                                      for m in info["inputs_missing"])
    info["inputs_used"]["phase_minutes"] = {k: str(v) for k, v in info["phase_minutes"].items()}
    del info["inputs_missing"], info["phase_minutes"]
    log(f"  genotype: {len(rec):,} records, {len(defs):,} definitions, {len(Ud):,} units + {len(Up):,} pseudo "
        f"units ({(time.time() - t0) / 60:.1f} min)")
    return info_finish(info, t0)


def _case_variants(defs) -> int:
    if not len(defs):
        return 0
    g = defs.loc[defs["kind"] == 0, "gene_text"].astype(str)
    u = g.str.upper()
    return int((u.groupby(u).transform("size") > 1).sum())


def _nan_counts(out, Ug, defs, U) -> dict:
    """Values that are not computable, per unit (names without a dot: they become counts.nan_<name> of the part's
    info record, which the xref stage's FileSpec declares as counts.*)."""
    res = {}
    for k in KINDS:
        p = _p(out, f"{GT}/{k}/T.npy")
        if os.path.exists(p):
            a = _load(out, f"{GT}/{k}/T.npy")
            res[f"{k}_T"] = int(np.isnan(a).sum())
            del a
    if len(defs):
        res["definitions_max_jaccard_other"] = int(np.isnan(defs["max_jaccard_other"].to_numpy(np.float64)).sum())
        res["definitions_min_phi_other"] = int(np.isnan(defs["min_phi_other"].to_numpy(np.float64)).sum())
    return res


def _empty_arrays(out, Ug, G, D):
    for k in KINDS:
        for nm in _arrays_spec(k):
            dt = np.int16 if nm in ("n_alt_used", "n_cmp_used") else (bool if nm == "own_used" else np.float32)
            n = G if k in GENE_KINDS else D
            fill = 0 if dt is np.int16 else (False if dt is bool else np.nan)
            common.write_array(np.full((Ug, n), fill, dtype=dt), out, f"{GT}/{k}/{nm}.npy")


# ----------------------------------------------------------------------------- need (4.3)
def _test_groups_gb(dims, opts, notes) -> float:
    """The holds of comparisons.test_groups: comparisons phase E ("E set tests"), read from comparisons.need's notes
    (no copy of its formula). Raises when comparisons.need gives no such note (VALIDATE-REFERENCE-107)."""
    from .. import comparisons
    nd = comparisons.need(dims, opts)
    for n in nd.notes:
        m = re.match(r"^E set tests: ([0-9.]+) GB", str(n))
        if m:
            notes.append(f"genotype: phase T reads comparisons.need: {n}")
            return float(m.group(1))
    raise ValueError("comparisons.need gives no 'E set tests: <GB> GB' note: the holds of comparisons.test_groups "
                     "are unknown to need_part")


def need_part(dims: common.Dims, opts) -> common.Need:
    """Memory, disk and time of the part (4.3): phase T (one block of GENO_BLOCK_UNITS units: the holds of
    comparisons.test_groups, the returned frames and the output block) is the peak; U_d and Q are counted from
    xref/genotype/units.parquet and organs.parquet when they exist (else U_D_PLAN, Q_PLAN), S0 from comparisons. A
    missing input means its plan value (noted); an unreadable one raises (VALIDATE-REFERENCE-107)."""
    from .. import comparisons
    G, D, L = int(dims.G), int(dims.D), int(dims.L)
    out = getattr(opts, "out", None) or ""
    U_d, Q, S0, notes = U_D_PLAN, Q_PLAN, int(round(S0_PLAN_FRAC * G)), []
    counted = False
    if out and _exists(out, f"{GT}/units.parquet"):
        u = pd.read_parquet(_p(out, f"{GT}/units.parquet"), columns=["unit_class"])
        U_d = int((u["unit_class"].to_numpy() == 0).sum())
        counted = True
    else:
        notes.append(f"genotype: {GT}/units.parquet absent: U_d is the plan value")
    if out and _exists(out, INPUTS["line_sets"]):
        import pyarrow.parquet as pq
        S0 = int(pq.ParquetFile(_p(out, INPUTS["line_sets"])).metadata.num_rows)
    else:
        notes.append(f"genotype: {INPUTS['line_sets']} absent: S0 is the plan value")
    if out and _exists(out, f"{GT}/organs.parquet"):
        Q = int(len(pd.read_parquet(_p(out, f"{GT}/organs.parquet"), columns=["organ"])))
    Ug = U_d + N_PSEUDO
    B = GENO_BLOCK_UNITS
    tg = _test_groups_gb(dims, opts, notes)
    mods = comparisons.MODULES_GB                   # the imported modules (comparisons' phase E holds them already)
    holds = {
        "R records and definitions": mods + (2000 * META_ROW_BYTES + U_d * 3 * (L * 8 + DEF_ROW_BYTES) + G * L) / 1e9,
        "T tests (one block)": tg + (2 * B * G * FRAME_GENE_BYTES + 2 * B * D * FRAME_DD_BYTES
                                     + B * G * OUT_GENE_BYTES) / 1e9,
        # P (float64) and Q (float32) of every unit, the BH copies of the definition family (Q_BH_BYTES per test)
        "Q families": mods + (Ug * G * (8 + 4) + U_d * G * Q_BH_BYTES) / 1e9,
        "O organ tables": mods + (ORGAN_PERMS * L + ORGAN_PERMS * Q * 8 + (Ug + S0) * Q * ORGAN_ROW_BYTES) / 1e9,
    }
    peak = max(holds, key=holds.get)
    notes += [f"genotype: {k} {v:.3f} GB" for k, v in holds.items()]
    notes.append(f"genotype: U_d {U_d} ({'counted' if counted else 'plan'}), pseudo units {N_PSEUDO}, S0 {S0}, Q {Q}")
    disk = {f"{GT}/response/*.npy": Ug * G * RESP_ARRAY_BYTES, f"{GT}/baseline/*.npy": Ug * G * BASE_ARRAY_BYTES,
            f"{GT}/cells/*.npy": Ug * D * DD_ARRAY_BYTES, f"{GT}/selectivity/*.npy": Ug * D * DD_ARRAY_BYTES,
            # every other file, by glob (test_scale: each output file is covered by a key): the tables (organ_groups
            # and the small ones: records, lines, organs, definitions, units, cset_records, organ_dd), the JSON files
            # (info.json, organ_groups_parts.json) and the flag units
            f"{GT}/*.parquet": (Ug + S0) * Q * ORGAN_ROW_BYTES + 2000 * META_ROW_BYTES + 3 * U_d * DEF_ROW_BYTES
            + Ug * 400 + S0 * 250 + Q * D * 20 + L * 300 + Q * 200,
            f"{GT}/*.json": 20_000,
            f"{GT}/flags/*": 5 * 20_000 + (L + Ug + 3 * U_d) * 20}
    bound = {}
    if not counted:
        for k in (f"{GT}/response/*.npy", f"{GT}/baseline/*.npy", f"{GT}/cells/*.npy", f"{GT}/selectivity/*.npy"):
            bound[k] = int(disk[k] * 3)
    return common.Need(stage="xref", mem_holds={peak: holds[peak]}, disk_bytes=disk, tmp_bytes={}, notes=notes,
                       disk_bound=bound)
