"""relabel_synthetic - variant copies of a synthetic data folder for the invariance runs (contract 5.7; 80-harness-docs
section 3).

    python3 tests/relabel_synthetic.py SRC DST --variant R|N|K|P|D|S|X [--seed 0]
            [--reference-cache SRC_CACHE DST_CACHE] [--vehicle-name VEH_TF0]

Variants (labels are those of schema.KEY_ENTITY: gene symbol / ensembl_id / token_id, drug, line cell_line_id =
cellosaurus_id / cell_name / depmap_id, plate label, sample):
  R  every label replaced by <prefix><k:06d>, k a random permutation of the label set (prefixes G_, ENSRG, DRUG_,
     CVCL_R, LN_, ACH-R, PLATE_, S_); data, the four metadata files and the DE table; truth linked.
  N  new labels in the source's own form, none of them in any label set or in the reference cache; data, metadata,
     DE table, reference cache copy and truth.
  K  a derangement of the existing labels inside each entity kind (a gene's symbol and ensembl_id move together, a
     line's labels move together); same files as N.
  P  token ids permuted (ids below 3 fixed), entries 1.. of each cell shuffled (entry 0 first), rows shuffled inside
     each row group, row groups and file numbers permuted, metadata row orders shuffled; truth token ids mapped.
  D  the vehicle label renamed (DMSO_TF -> --vehicle-name) in data, sample metadata, DE table and truth.
  S  the same rows in base order, 5,003 rows per file and row groups of 701.
  X  the reference cache copy emptied of every gene and drug record (each file kept with its header only).
The vehicle (labels starting with DMSO) keeps its label in R, N and K. Random draws come from
numpy.random.default_rng([seed, VARIANT_STREAM[variant]]) in one fixed order. Unchanged files are hard-linked;
parquet files are rewritten one row group at a time. DST/relabel_map.json records every map (format 1).
"""

import argparse
import ast
import csv
import gzip
import io
import json
import math
import os
import re
import string
import sys

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))

import _helpers as H  # noqa: E402

VARIANT_STREAM = {"R": 9001, "N": 9002, "K": 9003, "P": 9004, "D": 9005, "S": 9006, "X": 9007}
VARIANTS = tuple(VARIANT_STREAM)
VEHICLE = "DMSO_TF"
VEHICLE_PREFIX = "DMSO"
ROWS_S, GROUP_S = 5003, 701                    # variant S: rows per file, rows per row group
FIXED_TOKENS = 3                               # token ids below this keep their id in P (marker and special ids)
MAP_FORMAT = 1
TRUTH = "ground_truth.json"
MAP_FILE = "relabel_map.json"
CHEMBL = "chembl_drugs.json"
GTF_SUFFIX = ".gtf.gz"
HGNC = "hgnc_complete_set.txt"

META = {"gene": "metadata/gene_metadata.parquet", "drug": "metadata/drug_metadata.parquet",
        "sample": "metadata/sample_metadata.parquet", "line": "metadata/cell_line_metadata.parquet"}
DE_DIR = "metadata/pseudobulk_differential_expression"

R_PREFIX = {"gene.symbol": "G_", "gene.ensembl_id": "ENSRG", "drug.drug": "DRUG_", "line.cell_line_id": "CVCL_R",
            "line.cell_name": "LN_", "line.depmap_id": "ACH-R", "plate.plate_label": "PLATE_", "well.sample": "S_"}

# where each label field is written (relabel_map.json "columns"); "data." = the expression files
COLUMNS = {
    "gene.symbol": ["gene_metadata.gene_symbol", "cell_line_metadata.Driver_Gene_Symbol",
                    "drug_metadata.targets:each symbol", "de.gene_name", "truth", "cache:gtf gene_name",
                    "cache:hgnc symbol, prev_symbol, alias_symbol", "cache:chembl target gene_symbol"],
    "gene.ensembl_id": ["gene_metadata.ensembl_id", "truth", "cache:gtf gene_id", "cache:hgnc ensembl_gene_id"],
    "gene.token_id": ["gene_metadata.token_id", "data.genes", "truth:entities genes, added_tokens token_id"],
    "drug.drug": ["data.drug", "drug_metadata.drug", "sample_metadata.drug",
                  "sample_metadata.drugname_drugconc:drug part", "de.drug", "truth",
                  "cache:chembl drugs.drug, names.text, parts.text, molecules.pref_name"],
    "line.cell_line_id": ["data.cell_line_id", "cell_line_metadata.Cell_ID_Cellosaur", "de.Cell_ID_Cellosaur",
                          "truth"],
    "line.cellosaurus_id": ["the same map as line.cell_line_id (one label)"],
    "line.cell_name": ["cell_line_metadata.cell_name", "de.Cell_Name_Vevo", "truth"],
    "line.depmap_id": ["cell_line_metadata.Cell_ID_DepMap", "de.Cell_ID_DepMap", "truth"],
    "plate.plate_label": ["data.plate", "sample_metadata.plate", "truth"],
    "well.sample": ["data.sample", "sample_metadata.sample", "truth"],
}
NOT_MAPPED = ["de.plate (the DE table writes the plate number, not the plate label)",
              "data.BARCODE_SUB_LIB_ID, data.moa-fine, data.canonical_smiles, data.pubchem_cid (properties)"]


class RelabelError(ValueError):
    pass


# ------------------------------------------------------------------------------------------------------ reading
def _data_files(root):
    d = os.path.join(root, "data")
    return sorted(f for f in os.listdir(d) if f.endswith(".parquet")) if os.path.isdir(d) else []


def _de_files(root):
    d = os.path.join(root, DE_DIR)
    return sorted(f for f in os.listdir(d) if f.endswith(".parquet")) if os.path.isdir(d) else []


def _read_meta(root, which, columns=None):
    p = os.path.join(root, META[which])
    return pq.read_table(p, columns=columns) if os.path.exists(p) else None


def _col(t, name):
    if t is None or name not in t.column_names:
        return []
    return [v for v in t.column(name).to_pylist() if v is not None]


def _unique_data(root, column):
    seen = set()
    for f in _data_files(root):
        p = os.path.join(root, "data", f)
        if column not in pq.read_schema(p).names:
            continue
        a = pq.read_table(p, columns=[column]).column(0)
        seen.update(v for v in pc.unique(a).to_pylist() if v is not None)
    return seen


def is_vehicle(label):
    return str(label).upper().startswith(VEHICLE_PREFIX)


def label_sets(src):
    """The entities of each kind with their labels (sorted, label-free order of the source's own strings)."""
    gm = _read_meta(src, "gene")
    genes = sorted(zip(_col(gm, "gene_symbol"), _col(gm, "ensembl_id"), _col(gm, "token_id")))
    dm, sm = _read_meta(src, "drug", ["drug"]), _read_meta(src, "sample")
    drugs = set(_col(dm, "drug")) | set(_col(sm, "drug")) | _unique_data(src, "drug")
    for f in _de_files(src):
        drugs |= set(v for v in pc.unique(pq.read_table(os.path.join(src, DE_DIR, f), columns=["drug"])
                                          .column(0)).to_pylist() if v is not None)
    drugs = sorted(d for d in drugs if not is_vehicle(d))
    cm = _read_meta(src, "line")
    trip = sorted(set(zip(_col(cm, "Cell_ID_Cellosaur"), _col(cm, "cell_name"), _col(cm, "Cell_ID_DepMap"))))
    known = {t[0] for t in trip}
    trip += [(x, None, None) for x in sorted(_unique_data(src, "cell_line_id") - known)]
    plates = sorted(set(_col(sm, "plate")) | _unique_data(src, "plate"))
    samples = sorted(set(_col(sm, "sample")) | _unique_data(src, "sample"))
    return {"genes": genes, "drugs": drugs, "lines": trip, "plates": plates, "samples": samples}


def empty_maps():
    return {"gene": {"symbol": {}, "ensembl_id": {}, "token_id": {}}, "drug": {"drug": {}},
            "line": {"cell_line_id": {}, "cell_name": {}, "depmap_id": {}, "cellosaurus_id": {}},
            "plate": {"plate_label": {}}, "well": {"sample": {}}}


# ------------------------------------------------------------------------------------------------- the maps
def _r_maps(sets, rng):
    m = empty_maps()

    def perm(n):
        return rng.permutation(n) if n else np.zeros(0, dtype=np.int64)

    k = perm(len(sets["genes"]))
    for (sym, ens, _tok), ki in zip(sets["genes"], k):
        m["gene"]["symbol"][sym] = f"{R_PREFIX['gene.symbol']}{int(ki):06d}"
        m["gene"]["ensembl_id"][ens] = f"{R_PREFIX['gene.ensembl_id']}{int(ki):06d}"
    k = perm(len(sets["drugs"]))
    for d, ki in zip(sets["drugs"], k):
        m["drug"]["drug"][d] = f"{R_PREFIX['drug.drug']}{int(ki):06d}"
    k = perm(len(sets["lines"]))
    for (cid, name, dep), ki in zip(sets["lines"], k):
        m["line"]["cell_line_id"][cid] = f"{R_PREFIX['line.cell_line_id']}{int(ki):06d}"
        if name is not None:
            m["line"]["cell_name"][name] = f"{R_PREFIX['line.cell_name']}{int(ki):06d}"
        if dep is not None:
            m["line"]["depmap_id"][dep] = f"{R_PREFIX['line.depmap_id']}{int(ki):06d}"
    k = perm(len(sets["plates"]))
    for p, ki in zip(sets["plates"], k):
        m["plate"]["plate_label"][p] = f"{R_PREFIX['plate.plate_label']}{int(ki):06d}"
    k = perm(len(sets["samples"]))
    for s, ki in zip(sets["samples"], k):
        m["well"]["sample"][s] = f"{R_PREFIX['well.sample']}{int(ki):06d}"
    return m


def _derangement(n, rng):
    """Sattolo's algorithm: a random cyclic permutation (no fixed point when n >= 2)."""
    p = np.arange(n)
    for i in range(n - 1, 0, -1):
        j = int(rng.integers(0, i))
        p[i], p[j] = p[j], p[i]
    return p


def _k_maps(sets, rng):
    m = empty_maps()
    g = sets["genes"]
    for i, j in enumerate(_derangement(len(g), rng)):
        m["gene"]["symbol"][g[i][0]] = g[j][0]
        m["gene"]["ensembl_id"][g[i][1]] = g[j][1]
    d = sets["drugs"]
    for i, j in enumerate(_derangement(len(d), rng)):
        m["drug"]["drug"][d[i]] = d[j]
    ln = [t for t in sets["lines"] if t[1] is not None and t[2] is not None]
    for i, j in enumerate(_derangement(len(ln), rng)):
        m["line"]["cell_line_id"][ln[i][0]] = ln[j][0]
        m["line"]["cell_name"][ln[i][1]] = ln[j][1]
        m["line"]["depmap_id"][ln[i][2]] = ln[j][2]
    rest = [t[0] for t in sets["lines"] if t[1] is None or t[2] is None]
    for i, j in enumerate(_derangement(len(rest), rng)):
        m["line"]["cell_line_id"][rest[i]] = rest[j]
    p = sets["plates"]
    for i, j in enumerate(_derangement(len(p), rng)):
        m["plate"]["plate_label"][p[i]] = p[j]
    s = sets["samples"]
    for i, j in enumerate(_derangement(len(s), rng)):
        m["well"]["sample"][s[i]] = s[j]
    return m


_UP, _LO, _DIG = string.ascii_uppercase, string.ascii_lowercase, string.digits


def _pick(rng, alphabet, n):
    return "".join(alphabet[int(i)] for i in rng.integers(0, len(alphabet), n))


def _form_of(labels):
    """(prefix, digits) of labels written as <letters/punctuation><digits>, e.g. plate12 -> ('plate', 1..2)."""
    pre, widths = None, []
    for x in labels:
        mm = re.match(r"^(\D*)(\d+)$", str(x))
        if not mm:
            return None
        if pre is None:
            pre = mm.group(1)
        elif pre != mm.group(1):
            return None
        widths.append(len(mm.group(2)))
    return (pre, min(widths), max(widths)) if pre is not None else None


def _n_draw(rng, kind, used, form=None):
    for _ in range(100000):
        if kind == "symbol":
            s = _pick(rng, _UP, int(rng.integers(2, 7))) + _pick(rng, _DIG, int(rng.integers(1, 3)))
        elif kind == "ensembl":
            s = "ENSG" + _pick(rng, _DIG, 11)
        elif kind == "drug":
            s = _pick(rng, _UP, 1) + _pick(rng, _LO, int(rng.integers(5, 10)))
        elif kind == "line_name":
            s = _pick(rng, _UP, int(rng.integers(1, 4))) + "-" + _pick(rng, _DIG, int(rng.integers(1, 5)))
        elif kind == "line_id":
            s = "CVCL_" + _pick(rng, _UP + _DIG, 4)
        elif kind == "depmap":
            s = "ACH-" + _pick(rng, _DIG, 6)
        else:                                  # plates, samples: the source's own <prefix><digits> form
            pre, lo, hi = form
            s = pre + _pick(rng, _DIG, int(rng.integers(lo, hi + 1)))
        if s.upper() not in used and not s.upper().startswith(VEHICLE_PREFIX):
            used.add(s.upper())
            return s
    raise RelabelError(f"variant N: no free {kind} label after 100000 draws")


def _n_maps(sets, rng, used):
    m = empty_maps()
    for sym, ens, _tok in sets["genes"]:
        m["gene"]["symbol"][sym] = _n_draw(rng, "symbol", used)
        m["gene"]["ensembl_id"][ens] = _n_draw(rng, "ensembl", used)
    for d in sets["drugs"]:
        m["drug"]["drug"][d] = _n_draw(rng, "drug", used)
    for cid, name, dep in sets["lines"]:
        m["line"]["cell_line_id"][cid] = _n_draw(rng, "line_id", used)
        if name is not None:
            m["line"]["cell_name"][name] = _n_draw(rng, "line_name", used)
        if dep is not None:
            m["line"]["depmap_id"][dep] = _n_draw(rng, "depmap", used)
    for key, field, kind in (("plates", ("plate", "plate_label"), "plate"), ("samples", ("well", "sample"), "sample")):
        form = _form_of(sets[key]) or (("plate" if kind == "plate" else "smp_"), 4, 4)
        for x in sets[key]:
            m[field[0]][field[1]][x] = _n_draw(rng, kind, used, form)
    return m


def _p_token_map(sets, rng):
    # distinct token ids: a token may have several gene metadata rows (CORE-60; planted duplicate_gene_row)
    toks = sorted({int(t) for _s, _e, t in sets["genes"] if int(t) >= FIXED_TOKENS})
    perm = rng.permutation(len(toks)) if toks else np.zeros(0, dtype=np.int64)
    return {str(a): int(toks[int(b)]) for a, b in zip(toks, perm)}


def _check_one_to_one(maps):
    for ent, fields in maps.items():
        for f, mp in fields.items():
            vals = list(mp.values())
            if len(set(map(str, vals))) != len(vals):
                raise RelabelError(f"relabel map {ent}.{f} is not one-to-one")


def flat_string_map(maps):
    """label -> new label over every string field (token ids excluded); a string that is a label of two fields with
    different new labels is an error."""
    out = {}
    for ent, fields in maps.items():
        for f, mp in fields.items():
            if f == "token_id":
                continue
            for a, b in mp.items():
                if a in out and out[a] != b:
                    raise RelabelError(f"label {a!r} maps to {out[a]!r} and {b!r}")
                out[a] = b
    return out


# --------------------------------------------------------------------------------------------- parquet rewriting
def map_strings(arr, fn):
    """A string array with every distinct value v replaced by fn(v) (nulls kept)."""
    if isinstance(arr, pa.ChunkedArray):
        arr = arr.combine_chunks() if arr.num_chunks else pa.array([], type=arr.type)
    if len(arr) == 0:
        return arr
    d = arr.dictionary_encode()
    vals = d.dictionary.to_pylist()
    new = pa.array([fn(v) if v is not None else None for v in vals], type=arr.type)
    return new.take(d.indices)


def _dict_fn(mp):
    return lambda v: mp.get(v, v)


def _list_fn(mp):
    """'RRM2, RRM1' -> each element mapped, separators kept."""
    def fn(v):
        parts = re.split(r"(\s*[,;|]\s*)", v)
        return "".join(mp.get(p, p) if i % 2 == 0 else p for i, p in enumerate(parts))
    return fn


_DDC_FIRST = re.compile(r"\(\s*('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")")


def map_drugname_drugconc(text, mp):
    """"[('Aspirin', 0.05, 'uM')]" with the drug part of each tuple mapped; every other character kept."""
    def sub(mm):
        try:
            d = ast.literal_eval(mm.group(1))
        except (ValueError, SyntaxError):
            return mm.group(0)
        if not isinstance(d, str) or d not in mp:
            return mm.group(0)
        return mm.group(0)[: mm.start(1) - mm.start(0)] + repr(mp[d])
    return _DDC_FIRST.sub(sub, text)


def _map_table(t, colfns):
    for name, fn in colfns.items():
        if name in t.column_names and fn is not None:
            i = t.column_names.index(name)
            t = t.set_column(i, t.schema.field(i), map_strings(t.column(i), fn))
    return t


def _write_groups(dst, schema, groups):
    """Writes the tables of `groups` (an iterator) as one row group each; returns (rows, row groups)."""
    tmp = dst + ".part"
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    n = k = 0
    w = pq.ParquetWriter(tmp, schema)
    try:
        for t in groups:
            if len(t):
                w.write_table(t.cast(schema), row_group_size=len(t))
                n += len(t)
                k += 1
    finally:
        w.close()
    if os.path.lexists(dst):
        os.remove(dst)
    os.replace(tmp, dst)
    return n, k


def _rewrite_parquet(src, dst, fn_group, order=None):
    """dst = src with fn_group(table, index) applied to each row group (in `order` if given)."""
    pf = pq.ParquetFile(src)
    try:
        idx = list(range(pf.metadata.num_row_groups)) if order is None else list(order)
        return _write_groups(dst, pf.schema_arrow, (fn_group(pf.read_row_group(g), g) for g in idx))
    finally:
        pf.close()


def _relabel_parquet(src, dst, colfns):
    return _rewrite_parquet(src, dst, lambda t, _g: _map_table(t, colfns))


def _shuffle_rows(t, rng):
    return t.take(pa.array(rng.permutation(len(t)))) if len(t) > 1 else t


def _p_cells(t, lut, rng):
    """genes mapped through lut, entries 1.. of each cell shuffled (expressions keep their pairing)."""
    gi, ei = t.column_names.index("genes"), t.column_names.index("expressions")
    genes, expr = t.column(gi).combine_chunks(), t.column(ei).combine_chunks()
    lens = pc.list_value_length(genes).to_numpy(zero_copy_only=False).astype(np.int64)
    vals = pc.list_flatten(genes).to_numpy(zero_copy_only=False)
    ev = pc.list_flatten(expr).to_numpy(zero_copy_only=False)
    if len(vals):
        if vals.max() >= len(lut):
            raise RelabelError(f"token id {int(vals.max())} has no gene_metadata row")
        vals = lut[vals]
    cell = np.repeat(np.arange(len(lens)), lens)
    starts = np.concatenate([[0], np.cumsum(lens)[:-1]]) if len(lens) else np.zeros(0, dtype=np.int64)
    key = rng.random(len(vals))
    key[starts[lens > 0]] = -1.0                 # entry 0 (the marker) stays first
    order = np.lexsort((key, cell))
    off = pa.array(np.concatenate([[0], np.cumsum(lens)]).astype(np.int32))
    gf, ef = t.schema.field(gi), t.schema.field(ei)
    ng = pa.ListArray.from_arrays(off, pa.array(vals[order], type=gf.type.value_type), type=gf.type)
    ne = pa.ListArray.from_arrays(off, pa.array(ev[order], type=ef.type.value_type), type=ef.type)
    return t.set_column(gi, gf, ng).set_column(ei, ef, ne)


# ------------------------------------------------------------------------------------------------- reference cache
_GTF_ATTR = re.compile(r'(gene_name|gene_id) "([^"]*)"')


def _cache_strings(cache_dir):
    """Every gene and drug label string of the cache (upper case), for variant N's 'not in the cache' rule."""
    out = set()
    if not cache_dir or not os.path.isdir(cache_dir):
        return out
    for f in os.listdir(cache_dir):
        p = os.path.join(cache_dir, f)
        if f.endswith(GTF_SUFFIX):
            with gzip.open(p, "rt", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    out.update(v.upper() for _k, v in _GTF_ATTR.findall(line))
        elif f == CHEMBL:
            with open(p, encoding="utf-8") as fh:
                snap = json.load(fh)
            for d in snap.get("drugs") or []:
                out.add(str(d.get("drug", "")).upper())
                out.update(str(n.get("text", "")).upper() for n in d.get("names") or [])
                out.update(str(n.get("text", "")).upper() for n in d.get("parts") or [])
            for m in _values(snap.get("molecules")):
                out.add(str(m.get("pref_name") or "").upper())
            for t in _values(snap.get("targets")):
                out.update(str(c.get("gene_symbol") or "").upper() for c in t.get("components") or [])
        elif f == HGNC:
            with open(p, encoding="utf-8", newline="") as fh:
                for row in csv.DictReader(fh, delimiter="\t"):
                    for c in ("symbol", "prev_symbol", "alias_symbol", "ensembl_gene_id"):
                        out.update(x.strip().upper() for x in (row.get(c) or "").strip('"').split("|"))
    out.discard("")
    return out


def _values(x):
    return list(x.values()) if isinstance(x, dict) else list(x or [])


def _name_variants(label):
    try:
        from tahoemap.reference import name_variants
        return list(name_variants(label))
    except Exception:                          # noqa: BLE001 - the tool works without the package importable
        return [("name", label)]


def _drug_text_map(dmap):
    """Upper-case name variant -> (rule, new text): each name rule of the old label to the same rule of the new
    label (the new label itself when the new label has no such variant)."""
    out = {}
    for old, new in dmap.items():
        nv = dict()
        for rule, v in _name_variants(new):
            nv.setdefault(rule, v)
        for rule, v in _name_variants(old):
            out.setdefault(v.upper(), nv.get(rule, new))
    return out


def _gzip_text(path, text):
    tmp = path + ".part"
    with open(tmp, "wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
            gz.write(text.encode("utf-8"))
    os.replace(tmp, path)


def _write_text(path, text):
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    os.replace(tmp, path)


def write_cache(src_cache, dst_cache, variant, maps):
    """The reference cache copy of a variant: N/K labels mapped, X records removed, others linked unchanged.
    Returns {file: what was done}."""
    if os.path.lexists(dst_cache):
        H.remove_tree(dst_cache)
    os.makedirs(dst_cache, exist_ok=True)
    H.link_tree(src_cache, dst_cache)
    done = {}
    if variant not in ("N", "K", "X"):
        return done
    sym, ens = maps["gene"]["symbol"], maps["gene"]["ensembl_id"]
    dmap = maps["drug"]["drug"]
    texts = _drug_text_map(dmap) if variant != "X" else {}
    for f in sorted(os.listdir(dst_cache)):
        p = os.path.join(dst_cache, f)
        if not os.path.isfile(p):
            continue
        if f.endswith(GTF_SUFFIX):
            with gzip.open(p, "rt", encoding="utf-8", errors="replace") as fh:
                lines = fh.read().splitlines(keepends=True)
            if variant == "X":
                lines = [x for x in lines if x.startswith("#")]
            else:
                def sub(mm):
                    mp = sym if mm.group(1) == "gene_name" else ens
                    return f'{mm.group(1)} "{mp.get(mm.group(2), mm.group(2))}"'
                lines = [x if x.startswith("#") else _GTF_ATTR.sub(sub, x) for x in lines]
            os.remove(p)
            _gzip_text(p, "".join(lines))
            done[f] = "header only" if variant == "X" else "gene_name, gene_id mapped"
        elif f == CHEMBL:
            with open(p, encoding="utf-8") as fh:
                snap = json.load(fh)
            if variant == "X":
                for k in list(snap):              # drugs, molecules, mechanisms, targets and every other record list
                    if isinstance(snap[k], (dict, list)) and k != "requests":
                        snap[k] = {} if isinstance(snap[k], dict) else []
            else:
                for d in snap.get("drugs") or []:
                    d["drug"] = dmap.get(d.get("drug"), d.get("drug"))
                    for n in (d.get("names") or []) + (d.get("parts") or []):
                        t = n.get("text")
                        if isinstance(t, str) and t.upper() in texts:
                            n["text"] = texts[t.upper()]
                for m in _values(snap.get("molecules")):
                    pn = m.get("pref_name")
                    if isinstance(pn, str) and pn.upper() in texts:
                        m["pref_name"] = texts[pn.upper()].upper()
                for t in _values(snap.get("targets")):
                    for c in t.get("components") or []:
                        if c.get("gene_symbol") in sym:
                            c["gene_symbol"] = sym[c["gene_symbol"]]
            os.remove(p)
            _write_text(p, json.dumps(snap, ensure_ascii=False, indent=0))
            done[f] = "records removed" if variant == "X" else "drug names, pref_name, target symbols mapped"
        elif f == HGNC:
            with open(p, encoding="utf-8", newline="") as fh:
                text = fh.read()
            rows = list(csv.reader(io.StringIO(text), delimiter="\t"))
            if variant != "X" and rows:
                head = rows[0]
                cols = {c: head.index(c) for c in ("symbol", "prev_symbol", "alias_symbol", "ensembl_gene_id")
                        if c in head}
                for r in rows[1:]:
                    for c, i in cols.items():
                        if i < len(r):
                            mp = ens if c == "ensembl_gene_id" else sym
                            q = r[i].startswith('"')
                            parts = [mp.get(x, x) for x in r[i].strip('"').split("|")]
                            r[i] = ('"' if q else "") + "|".join(parts) + ('"' if q else "")
            out = io.StringIO()
            csv.writer(out, delimiter="\t", lineterminator="\n").writerows(rows[:1] if variant == "X" else rows)
            os.remove(p)
            _write_text(p, out.getvalue())
            done[f] = "header only" if variant == "X" else "symbol, prev_symbol, alias_symbol, ensembl_gene_id mapped"
        elif variant == "X" and f.endswith((".txt", ".tsv", ".gmt")):
            with open(p, encoding="utf-8", errors="replace") as fh:
                first = fh.readline()
            os.remove(p)
            _write_text(p, first if f.endswith((".txt", ".tsv")) else "")
            done[f] = "header only"
    return done


# ---------------------------------------------------------------------------------------------------- the truth
def map_truth(obj, smap, tmap=None):
    """The truth with every label string (values and keys, including 'a|b' and 'kind:a|b' keys) mapped through smap
    and the token ids (ints under 'genes' and 'token_id') through tmap. Prose strings are left as they are."""
    def key(k):
        if k in smap:
            return smap[k]
        head, sep, rest = k.partition(":") if ":" in k and k.split(":", 1)[0].replace("_", "").isalpha() else (
            "", "", k)
        parts = rest.split("|")
        if all(p in smap or p == "" for p in parts) and any(p in smap for p in parts):
            return head + sep + "|".join(smap.get(p, p) for p in parts)
        return k

    def walk(x, parent=""):
        if isinstance(x, dict):
            return {key(k): walk(v, k) for k, v in x.items()}
        if isinstance(x, list):
            return [walk(v, parent) for v in x]
        if isinstance(x, str):
            return smap.get(x, x)
        if tmap and isinstance(x, int) and not isinstance(x, bool) and parent in ("genes", "token_id"):
            return tmap.get(str(x), x)
        return x
    return walk(obj)


# ------------------------------------------------------------------------------------------------------ variants
def _data_colfns(smaps, vehicle_map=None):
    dm = dict(smaps["drug"]["drug"])
    if vehicle_map:
        dm.update(vehicle_map)
    return {"drug": _dict_fn(dm) if dm else None,
            "sample": _dict_fn(smaps["well"]["sample"]) if smaps["well"]["sample"] else None,
            "cell_line_id": _dict_fn(smaps["line"]["cell_line_id"]) if smaps["line"]["cell_line_id"] else None,
            "plate": _dict_fn(smaps["plate"]["plate_label"]) if smaps["plate"]["plate_label"] else None}


def _meta_colfns(maps, dm):
    g, ln = maps["gene"], maps["line"]
    return {
        "gene": {"gene_symbol": _dict_fn(g["symbol"]), "ensembl_id": _dict_fn(g["ensembl_id"])},
        "drug": {"drug": _dict_fn(dm), "targets": _list_fn(g["symbol"])},
        "sample": {"drug": _dict_fn(dm), "plate": _dict_fn(maps["plate"]["plate_label"]),
                   "sample": _dict_fn(maps["well"]["sample"]),
                   "drugname_drugconc": lambda v: map_drugname_drugconc(v, dm)},
        "line": {"cell_name": _dict_fn(ln["cell_name"]), "Cell_ID_DepMap": _dict_fn(ln["depmap_id"]),
                 "Cell_ID_Cellosaur": _dict_fn(ln["cell_line_id"]), "Driver_Gene_Symbol": _dict_fn(g["symbol"])},
        "de": {"gene_name": _dict_fn(g["symbol"]), "drug": _dict_fn(dm),
               "Cell_ID_Cellosaur": _dict_fn(ln["cell_line_id"]), "Cell_ID_DepMap": _dict_fn(ln["depmap_id"]),
               "Cell_Name_Vevo": _dict_fn(ln["cell_name"])},
    }


def _changed_paths(variant):
    meta = [META[k] for k in META]
    if variant in ("R", "N", "K", "D"):
        return {"data", DE_DIR} | set(meta) | ({TRUTH} if variant in ("N", "K", "D") else set())
    if variant == "P":
        return {"data", DE_DIR, TRUTH} | set(meta)
    if variant == "S":
        return {"data"}
    return set()


def _excluded(variant):
    ch = _changed_paths(variant)

    def ex(rel):
        rel = rel.replace("\\", "/")
        return any(rel == c or rel.startswith(c + "/") for c in ch)
    return ex


def _files_record(dst):
    files = _data_files(dst)
    n = rg = 0
    for f in files:
        md = pq.read_metadata(os.path.join(dst, "data", f))
        n += md.num_rows
        rg = max(rg, max((md.row_group(i).num_rows for i in range(md.num_row_groups)), default=0))
    first = pq.read_metadata(os.path.join(dst, "data", files[0])).num_rows if files else 0
    return {"rows_per_file": first, "row_group": rg, "n_files": len(files), "rows": n}


def _relabel_all(src, dst, maps, vehicle_map=None):
    dm = dict(maps["drug"]["drug"])
    if vehicle_map:
        dm.update(vehicle_map)
    data_fns = _data_colfns(maps, vehicle_map)
    for f in _data_files(src):
        _relabel_parquet(os.path.join(src, "data", f), os.path.join(dst, "data", f), data_fns)
    mf = _meta_colfns(maps, dm)
    for k, rel in META.items():
        if os.path.exists(os.path.join(src, rel)):
            _relabel_parquet(os.path.join(src, rel), os.path.join(dst, rel), mf[k])
    for f in _de_files(src):
        _relabel_parquet(os.path.join(src, DE_DIR, f), os.path.join(dst, DE_DIR, f), mf["de"])


def _variant_p(src, dst, sets, rng):
    tmap = _p_token_map(sets, rng)
    top = max([int(t) for _s, _e, t in sets["genes"]] + [FIXED_TOKENS])
    lut = np.arange(top + 1, dtype=np.int64)
    for a, b in tmap.items():
        lut[int(a)] = b
    files = _data_files(src)
    fperm = rng.permutation(len(files)) if files else []
    for i, f in enumerate(files):
        gorder = rng.permutation(pq.read_metadata(os.path.join(src, "data", f)).num_row_groups)
        out = os.path.join(dst, "data", files[int(fperm[i])])
        _rewrite_parquet(os.path.join(src, "data", f), out,
                         lambda t, _g: _shuffle_rows(_p_cells(t, lut, rng), rng), order=gorder)
    for k, rel in META.items():
        if not os.path.exists(os.path.join(src, rel)):
            continue
        def fn(t, _g, k=k):
            if k == "gene" and "token_id" in t.column_names:
                i = t.column_names.index("token_id")
                a = t.column(i).to_numpy()
                t = t.set_column(i, t.schema.field(i), pa.array(lut[a.astype(np.int64)], type=t.schema.field(i).type))
            return _shuffle_rows(t, rng)
        _rewrite_parquet(os.path.join(src, rel), os.path.join(dst, rel), fn)
    for f in _de_files(src):
        ng = pq.read_metadata(os.path.join(src, DE_DIR, f)).num_row_groups
        _rewrite_parquet(os.path.join(src, DE_DIR, f), os.path.join(dst, DE_DIR, f),
                         lambda t, _g: _shuffle_rows(t, rng), order=rng.permutation(ng))
    maps = empty_maps()
    maps["gene"]["token_id"] = tmap
    return maps, tmap


def _variant_s(src, dst):
    files = _data_files(src)
    total = sum(pq.read_metadata(os.path.join(src, "data", f)).num_rows for f in files)
    if not files:
        return
    schema = pq.read_schema(os.path.join(src, "data", files[0]))
    n_out = max(1, math.ceil(total / ROWS_S))

    def rows():
        for f in files:
            pf = pq.ParquetFile(os.path.join(src, "data", f))
            try:
                for g in range(pf.metadata.num_row_groups):
                    yield pf.read_row_group(g)
            finally:
                pf.close()

    it = rows()
    buf, k = [], 0
    have = 0

    def take(n):
        nonlocal have
        out, need = [], n
        while need > 0 and buf:
            t = buf[0]
            if len(t) <= need:
                out.append(buf.pop(0))
                need -= len(t)
            else:
                out.append(t.slice(0, need))
                buf[0] = t.slice(need)
                need = 0
        have -= n - need
        return pa.concat_tables(out) if out else None

    for k in range(n_out):
        want = min(ROWS_S, total - k * ROWS_S)
        while have < want:
            t = next(it)
            buf.append(t)
            have += len(t)
        block = take(want)
        groups = (block.slice(o, GROUP_S) for o in range(0, len(block), GROUP_S))
        _write_groups(os.path.join(dst, "data", f"train-{k:05d}-of-{n_out:05d}.parquet"), schema, groups)


def make_variant(src, dst, variant, seed=0, cache=None, vehicle_name="VEH_TF0"):
    """Writes the variant copy of SRC at DST (and the cache copy when cache=(SRC_CACHE, DST_CACHE)); returns the
    relabel map (also written to DST/relabel_map.json)."""
    variant = variant.split(":")[0]
    if variant not in VARIANT_STREAM:
        raise RelabelError(f"unknown variant {variant!r} (one of {', '.join(VARIANTS)})")
    if not os.path.isdir(src):
        raise RelabelError(f"no source folder {src}")
    if H.is_inside(dst, src) or H.is_inside(src, dst):
        raise RelabelError("SRC and DST must not contain each other")
    rng = np.random.default_rng([int(seed), VARIANT_STREAM[variant]])
    if os.path.lexists(dst):
        H.add_work_root(os.path.dirname(os.path.abspath(dst)))
        H.remove_tree(dst)
    os.makedirs(dst)
    H.link_tree(src, dst, exclude=_excluded(variant))
    sets = label_sets(src) if variant in ("R", "N", "K", "P") else None
    maps, tmap, vmap = empty_maps(), None, None
    if variant == "R":
        maps = _r_maps(sets, rng)
    elif variant == "K":
        maps = _k_maps(sets, rng)
    elif variant == "N":
        used = {s.upper() for t in sets["genes"] for s in (t[0], t[1])} | {d.upper() for d in sets["drugs"]}
        used |= {str(x).upper() for t in sets["lines"] for x in t if x is not None}
        used |= {str(x).upper() for x in sets["plates"] + sets["samples"]}
        cm = _read_meta(src, "line", ["Driver_Gene_Symbol"])
        dm = _read_meta(src, "drug", ["targets"])
        used |= {str(x).upper() for x in _col(cm, "Driver_Gene_Symbol")}
        used |= {p.strip().upper() for x in _col(dm, "targets") for p in re.split(r"[,;|]", str(x))}
        used |= _cache_strings(cache[0] if cache else os.path.join(HERE, "fixtures", "reference_cache"))
        maps = _n_maps(sets, rng, used)
    elif variant == "D":
        if is_vehicle(vehicle_name) or not vehicle_name:
            raise RelabelError(f"--vehicle-name {vehicle_name!r} must not start with {VEHICLE_PREFIX}")
        vmap = {VEHICLE: vehicle_name}
        maps["drug"]["drug"] = dict(vmap)
    maps["line"]["cellosaurus_id"] = dict(maps["line"]["cell_line_id"])
    _check_one_to_one(maps)
    if variant in ("R", "N", "K"):
        _relabel_all(src, dst, maps)
    elif variant == "D":
        _relabel_all(src, dst, empty_maps(), vehicle_map=vmap)
    elif variant == "P":
        pm, tmap = _variant_p(src, dst, sets, rng)
        maps["gene"]["token_id"] = pm["gene"]["token_id"]
    elif variant == "S":
        _variant_s(src, dst)
    cache_done = {}
    if cache:
        cache_done = write_cache(cache[0], cache[1], variant, maps)
    labels_of = "variant" if variant in ("N", "K", "P", "D") else "base"
    tp = os.path.join(src, TRUTH)
    if labels_of == "variant" and os.path.exists(tp):
        with open(tp, encoding="utf-8") as fh:
            truth = json.load(fh)
        truth = map_truth(truth, flat_string_map(maps), tmap)
        truth.setdefault("generator", {})
        if isinstance(truth["generator"], dict):
            truth["generator"]["labels_of"] = "variant"
        H.write_json(truth, os.path.join(dst, TRUTH))
    rec = {"format": MAP_FORMAT, "variant": variant, "seed": int(seed), "labels_of_truth": labels_of,
           "maps": maps, "columns": COLUMNS, "not_mapped": NOT_MAPPED,
           "vehicle": {"base": VEHICLE, "variant": vehicle_name if variant == "D" else VEHICLE},
           "files": _files_record(dst), "cache": cache_done}
    H.write_json(rec, os.path.join(dst, MAP_FILE))
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--variant", required=True, choices=VARIANTS)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--reference-cache", nargs=2, metavar=("SRC_CACHE", "DST_CACHE"))
    ap.add_argument("--vehicle-name", default="VEH_TF0")
    a = ap.parse_args(argv)
    rec = make_variant(a.src, a.dst, a.variant, seed=a.seed, cache=tuple(a.reference_cache) if a.reference_cache
                       else None, vehicle_name=a.vehicle_name)
    n = {f"{e}.{f}": len(m) for e, fs in rec["maps"].items() for f, m in fs.items() if m}
    print(f"variant {a.variant} (seed {a.seed}) written to {a.dst}: " +
          (", ".join(f"{k} {v}" for k, v in n.items()) or "no label maps") +
          f"; {rec['files']['n_files']} data files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
