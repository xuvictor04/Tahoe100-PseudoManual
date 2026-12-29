"""explorer - pipeline stage `explorer`: the static explorer site over every result of a run (OUT/explorer).

What it writes (70-surfaces 6.2, 6.3; docs/explorer-data.md):
- the web volume OUT/explorer/web: the pages copied from tahoemap/explorer_app (index.html, app.css, app.js joined
  from js/*.js in name order), the d/ meta files (core, flags, files, embed, fdr, docs, keys, paths, volumes, hosts),
  the search shards d/search/<k>.js (label, symbol, token_id, ensembl_id per token: numeric entities only) and a copy
  of the gene map (map/gene_map.html and map/gene_map_data/ with stamp.explorer_base set to '../');
- the data volumes OUT/explorer/data_<k> (and data_dd_<k> with --with-line-dd): TSF1 shards addressed by keys
  (EXPLORER_PATHS of tahoemap/schema_parts/explorer_data.py; links.data_path formats them). Every file of a
  converted stage of the run is routed to the shards of its entity (schema_parts/explorer_data.routes): the rows of
  a table keyed by col go to the gene buckets g/ (16 tokens per file), the slices of an array with a gene axis to the
  token files x/, the rows of the arrays whose first axis is dd to the drug-dose files p/, and so on for lines,
  modules, drugs, plates, sets and genotype units; cross-references (reference/, xref/, validation/) to the xr/ files
  after the numbers; files without an entity key whole to t/ (numeric) or xr/v/ (cross-reference); suite lists
  (--with-suite-lists) to xr/suite/. Every part holds every row of its source for the file's keys (D5, A4): nothing
  is capped, nothing is chosen by a flag (A3). A source above data_volume_max_mb at REAL_DIMS (the well tensors
  tensor/R.npy, R_W0.npy, the build's group arrays) is listed in d/files.js with its bytes and that reason (R19).
- OUT/explorer/manifest.json (every file with its volume, bytes, sha256; the run id; the size-guard moves) and per
  volume MANIFEST.tsv and README.md.

Steps: A keys, sources and routes; B gene blocks (g/, x/, xr/g/; arrays read per block of tokens by file reads of
the block's slice, NpyFile);
C drug-dose blocks (p/); D the other keyed files (l/, m/, dr/, pl/, cs/, xr/dr/, xr/l, xr/m, xr/u/) and whole files
(t/, xr/v/, xr/suite/); E the web meta files and the map copy; F (--with-line-dd) y/ in blocks of drug-doses; G checks
(rows per part equal the source rows, limits, self-check of every SELF_CHECK_EVERY-th data file and every web meta
file), volumes, manifests, and the swap of explorer.tmp/ into explorer/ (R14).

VERSION history: 5 (objectivity plan): volumes data_<k>, routes from the schema, xr/ files, t/ files, d/volumes.js,
d/hosts.js per volume, no direction, review, group or below-the-cut files; 4: e1e107c.
"""

import base64
import concurrent.futures as cf
import hashlib
import json
import math
import os
import re
import struct
import zlib

import numpy as np
import pandas as pd

from . import common, keys, links, schema, surfaces, tsf_reader, xref_registry
from . import flags as F
from .schema_parts import explorer_data as ED

CONTRACT = "2.0.0"
VERSION = 5

P = ED.EXPLORER_PATHS
BUCKET = P["bucket"]                       # tokens per gene bucket file
ZLIB_LEVEL = 6
PAGES_MAX_MB = P["web_max_mb"]             # web volume (MiB) before the size guard moves parts to data_1
FILE_WARN_MB = P["file_warn_mb"]           # a file above this is reported
FILE_MAX_MB = P["file_max_mb"]             # a file above this is split by rows into <path>.part<k>.js
MAX_ENTRIES = P["max_entries"]             # entries per folder
MAX_PATH = P["max_path"]                   # characters of a path relative to its volume
SELF_CHECK_EVERY = 97                      # step G decodes every 97th data file (and every web meta file)
DATA_VOLUME_MAX_MB = P["data_volume_max_mb"]   # a data volume (one GitHub repository) at most
LINE_CHUNK = 256                           # tokens per block of step B at the floor (6.7)
DD_CHUNK = 16                              # drug-doses per block of step C (DB)
SYNC_BYTES = 32 * 2 ** 20                  # a shard of more raw bytes is written at once, outside the writer pool
MAX_FILTER_SCANS = 32                      # a pass with tables read by row filter: at most this many blocks ...
FILTER_BLOCK_GB = 0.25                     # ... unless a larger block would hold more than this
PENDING_BYTES = 96 * 2 ** 20               # raw bytes of the shards queued in the writer pool at most
Y_BYTES = 8                                # step F: bytes per value and array held (float32 slice, float16 copy, text)
I32_NA = -2 ** 31                          # the missing-value mark of an integer column stored as i32
U8_NA = 255                                # ... of a boolean column stored as u8
ROOT = "explorer"
APP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "explorer_app")
CODE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC_FILES = ("explorer.md", "explorer-data.md", "flags.md", "files.md", "method.md", "surfaces.md", "comparisons.md",
             "xref.md", "validation.md", "testing.md")
MOVES = ("d/search/", "d/files")           # web parts the size guard may move to data_1 (search shards beyond 0)
TEXT_FORMS = ("md", "txt", "gmt", "html", "js", "css", "canvas", "bin")


# ----------------------------------------------------------------------------- TSF1 container (writing)
_TYPE = {"<f4": "f32", "<f2": "f16", "<f8": "f64", "|i1": "i8", "|u1": "u8", "<i2": "i16", "<u2": "u16",
         "<i4": "i32", "<u4": "u32", "<i8": "i64", "<u8": "u64"}


class _Blobs:
    """The blob area of a container being written: each array 8-aligned, numbers little-endian, arrays with items
    of more than one byte stored byte-planar ('sh': 1)."""

    def __init__(self):
        self.parts = []
        self.off = 0

    def add(self, a, shape=True):
        a = np.asarray(a)
        if a.dtype == bool:
            a = a.astype(np.uint8)
        a = np.ascontiguousarray(a.astype(a.dtype.newbyteorder("<"), copy=False))
        t = _TYPE[a.dtype.str]
        sh = a.dtype.itemsize > 1
        if sh and a.size:          # byte-planar, from a view of the array's bytes (one copy)
            raw = a.reshape(-1).view(np.uint8).reshape(-1, a.dtype.itemsize).T.tobytes()
        else:
            raw = a.tobytes()
        return self.raw(raw, t, int(sh), list(a.shape) if shape else None)

    def raw(self, raw, t, sh, shape=None):
        pad = (-self.off) % 8
        if pad:
            self.parts.append(b"\0" * pad)
            self.off += pad
        spec = {"t": t, "off": self.off, "n": len(raw), "sh": sh}
        if shape is not None:
            spec["shape"] = shape
        self.parts.append(raw)
        self.off += len(raw)
        return spec


def jsonable(o):
    """o as JSON values (R15): numpy scalars as Python numbers, NaN as null, +inf / -inf as the strings 'inf' /
    '-inf', tuples and arrays as lists."""
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return jsonable(o.tolist())
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (float, np.floating)):
        f = float(o)
        if math.isnan(f):
            return None
        if math.isinf(f):
            return "inf" if f > 0 else "-inf"
        return f
    if o is None or isinstance(o, (int, str)):
        return o
    if o is pd.NA or o is pd.NaT:
        return None
    return str(o)


def _str_values(vals, isna):
    return [None if m else (x if isinstance(x, str) else str(x)) for x, m in zip(vals, isna)]


def _is_listlike(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _enc_col(name, s, bl):
    """Header entry of one table column (values into the blob area). 'pd' keeps the pandas dtype, so that
    tsf_reader.restore gives back the column as it was written; int64 columns are stored as int32 when every value
    fits (LOOKUPS-EXPLORER-83), else as float64."""
    dt = s.dtype
    pdn = str(dt)
    n = len(s)
    if isinstance(dt, pd.CategoricalDtype):
        s = s.astype(object)
        dt = s.dtype
    if dt == np.dtype(bool):
        return {"name": name, "pd": pdn, **bl.add(s.to_numpy(dtype=np.uint8), shape=False)}
    if isinstance(dt, pd.BooleanDtype):
        m = s.isna().to_numpy()
        v = np.where(m, U8_NA, s.fillna(False).to_numpy(dtype=bool).astype(np.uint8)).astype(np.uint8)
        return {"name": name, "pd": pdn, "na": U8_NA, **bl.add(v, shape=False)}
    if isinstance(dt, np.dtype) and dt.kind in "iu":
        v = s.to_numpy()
        if dt.itemsize == 8:
            if n == 0 or (int(v.min()) > I32_NA and int(v.max()) < 2 ** 31):
                v = v.astype(np.int32)
            else:
                v = v.astype(np.float64)
        return {"name": name, "pd": pdn, **bl.add(v, shape=False)}
    if pd.api.types.is_extension_array_dtype(dt) and pd.api.types.is_integer_dtype(dt):
        m = s.isna().to_numpy()
        v = s.to_numpy(dtype=np.float64, na_value=np.nan)
        ok = v[~m]
        if ok.size == 0 or (ok.min() > I32_NA and ok.max() < 2 ** 31):
            return {"name": name, "pd": pdn, "na": I32_NA,
                    **bl.add(np.where(m, I32_NA, np.nan_to_num(v)).astype(np.int32), shape=False)}
        return {"name": name, "pd": pdn, **bl.add(v, shape=False)}
    if isinstance(dt, np.dtype) and dt.kind == "f":
        return {"name": name, "pd": pdn, **bl.add(s.to_numpy(), shape=False)}
    if pd.api.types.is_extension_array_dtype(dt) and pd.api.types.is_float_dtype(dt):
        return {"name": name, "pd": pdn, **bl.add(s.to_numpy(dtype=np.float64, na_value=np.nan), shape=False)}
    vals = s.to_numpy(dtype=object)
    if n and any(_is_listlike(x) for x in vals):
        return {"name": name, "pd": pdn, "t": "json",
                "v": [jsonable(list(x)) if _is_listlike(x) else jsonable(x) for x in vals]}
    isna = np.asarray(pd.isna(vals), dtype=bool) if n else np.zeros(0, dtype=bool)
    nn = vals[~isna]
    if pdn == "object" and nn.size and all(isinstance(x, (bool, np.bool_)) for x in nn):
        v = np.where(isna, U8_NA, np.array([bool(x) if not m else False for x, m in zip(vals, isna)], dtype=np.uint8))
        return {"name": name, "pd": "object:bool", "na": U8_NA, **bl.add(v.astype(np.uint8), shape=False)}
    if pdn == "object" and nn.size and all(isinstance(x, (int, float, np.integer, np.floating))
                                           and not isinstance(x, (bool, np.bool_)) for x in nn):
        v = np.array([np.nan if m else float(x) for x, m in zip(vals, isna)], dtype=np.float64)
        return {"name": name, "pd": "object:num", **bl.add(v, shape=False)}
    strs = _str_values(vals, isna)
    if n >= 8:
        codes, uniq = pd.factorize(pd.Series(strs, dtype=object), use_na_sentinel=True)
        if len(uniq) * 2 <= n:
            d = [str(u) for u in uniq]
            if (codes < 0).any():
                codes = np.where(codes < 0, len(d), codes)
                d.append(None)
            ct = np.uint8 if len(d) <= 256 else (np.uint16 if len(d) <= 65536 else np.uint32)
            return {"name": name, "pd": pdn, "t": "dict", "d": d, "c": bl.add(codes.astype(ct), shape=False)}
    return {"name": name, "pd": pdn, "t": "str", "v": strs}


def encode(sid, run, kind, arrays=None, tables=None, meta=None, part=None):
    """The TSF1 container (bytes, before zlib) of a shard: arrays {name: numpy array}, tables {name: DataFrame},
    meta {name: JSON value}."""
    bl = _Blobs()
    head = {"fmt": 1, "id": sid, "run": run, "kind": kind, "meta": jsonable(meta or {}), "arrays": {}, "tables": {}}
    if part is not None:
        head["part"] = {"k": int(part[0]), "of": int(part[1])}
    for k, a in (arrays or {}).items():
        head["arrays"][k] = bl.add(a)
    for k, df in (tables or {}).items():
        head["tables"][k] = {"n": int(len(df)), "cols": [_enc_col(str(c), df[c], bl) for c in df.columns]}
    return b"".join(encode_pieces(sid, run, kind, arrays, tables, meta, part))


def encode_pieces(sid, run, kind, arrays=None, tables=None, meta=None, part=None):
    """The TSF1 container of a shard as a list of byte strings (header, then the blobs), not joined: write_text
    compresses them one at a time."""
    bl = _Blobs()
    head = {"fmt": 1, "id": sid, "run": run, "kind": kind, "meta": jsonable(meta or {}), "arrays": {}, "tables": {}}
    if part is not None:
        head["part"] = {"k": int(part[0]), "of": int(part[1])}
    for k, a in (arrays or {}).items():
        head["arrays"][k] = bl.add(a)
    for k, df in (tables or {}).items():
        head["tables"][k] = {"n": int(len(df)), "cols": [_enc_col(str(c), df[c], bl) for c in df.columns]}
    h = json.dumps(head, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode("ascii")
    return [tsf_reader.MAGIC + struct.pack("<I", len(h)) + h + b" " * ((-len(h)) % 8)] + bl.parts


def shard_text(sid, body, level=None):
    return (f'TAHOE_SHARD("{sid}","' + base64.b64encode(zlib.compress(body, ZLIB_LEVEL if level is None else level))
            .decode("ascii") + '");\n')


def write_text(path, sid, pieces):
    """Writes shard_text(sid, b"".join(pieces)) to path (via path.tmp and common.replace_file) without building it:
    the pieces are compressed one at a time (one zlib stream, the same bytes as zlib.compress of the whole) and the
    compressed bytes base64-encoded in blocks of a multiple of 3 bytes. Returns the bytes written."""
    co = zlib.compressobj(ZLIB_LEVEL)
    n = 0
    rest = b""
    with open(path + ".tmp", "wb") as fh:
        head = f'TAHOE_SHARD("{sid}","'.encode("ascii")
        fh.write(head)
        n += len(head)

        def emit(c, final=False):
            nonlocal rest, n
            c = rest + c
            cut = len(c) if final else len(c) - len(c) % 3
            if cut:
                b = base64.b64encode(c[:cut])
                fh.write(b)
                n += len(b)
            rest = c[cut:]
        for i in range(len(pieces)):
            emit(co.compress(pieces[i]))
            pieces[i] = b""             # each piece released once compressed
        emit(co.flush(), final=True)
        tail = b'");\n'
        fh.write(tail)
        n += len(tail)
    common.replace_file(path + ".tmp", path)
    return n


def _split_rows(n, k):
    edges = np.linspace(0, n, k + 1).round().astype(int)
    return list(zip(edges[:-1], edges[1:]))


SCAN_BATCH = 131072    # rows per record batch of a table scanned with a row filter


def scan_rows(path, cols, key, lo, hi):
    """Yields the rows of a parquet table whose `key` lies in [lo, hi], in file order, as DataFrames: row groups whose
    key statistics lie outside are skipped; the others are read in record batches of SCAN_BATCH rows, the key column
    first (a batch without a match decodes no other column). Memory: one batch, whatever the table's size."""
    import pyarrow.parquet as pq
    with pq.ParquetFile(path) as pf:            # closed before any rename (Windows)
        md = pf.metadata
        ki = pf.schema_arrow.get_field_index(key)
        for g in range(md.num_row_groups):
            stt = md.row_group(g).column(ki).statistics if ki >= 0 else None
            if stt is not None and stt.has_min_max and (stt.max < lo or stt.min > hi):
                continue
            for b in pf.iter_batches(batch_size=SCAN_BATCH, row_groups=[g], columns=list(cols)):
                kv = b.column(b.schema.get_field_index(key)).to_numpy(zero_copy_only=False)
                m = (kv >= lo) & (kv <= hi)
                if m.any():
                    df = b.to_pandas()
                    yield df[m].reset_index(drop=True) if not m.all() else df


class StreamTable:
    """The rows of a partitioned table for one file of a kind (a cs file: the random sets have G rows each), read
    part by part when the file is written (write_shard takes the next rows of each part in order), never whole:
    the rows are counted from the key column first (6.7 memory; review ED-R3)."""

    def __init__(self, path, cols, key, lo, hi, row_bytes):
        import pyarrow.parquet as pq
        self.path, self.cols, self.key, self.lo, self.hi = path, list(cols), key, lo, hi
        n = 0
        with pq.ParquetFile(path) as pf:
            md = pf.metadata
            ki = pf.schema_arrow.get_field_index(key)
            for g in range(md.num_row_groups):
                stt = md.row_group(g).column(ki).statistics if ki >= 0 else None
                if stt is not None and stt.has_min_max and (stt.max < lo or stt.min > hi):
                    continue
                kv = pf.read_row_group(g, columns=[key]).column(0).to_numpy(zero_copy_only=False)
                n += int(np.count_nonzero((kv >= lo) & (kv <= hi)))
        self.n = n
        self.nbytes = n * int(row_bytes)
        self.reset()

    def __len__(self):
        return self.n

    def reset(self):
        self._it = scan_rows(self.path, self.cols, self.key, self.lo, self.hi)
        self._buf = None

    def take(self, k):
        """The next k rows (a DataFrame with the table's columns)."""
        got, have = [], 0
        while have < k:
            if self._buf is None or not len(self._buf):
                self._buf = next(self._it, None)
                if self._buf is None:
                    break
            t = self._buf.iloc[:k - have]
            self._buf = self._buf.iloc[len(t):]
            got.append(t)
            have += len(t)
        if not got:
            import pyarrow.parquet as pq
            with pq.ParquetFile(self.path) as pf:
                return pf.schema_arrow.empty_table().select(self.cols).to_pandas()
        return pd.concat(got, ignore_index=True) if len(got) > 1 else got[0].reset_index(drop=True)

    def all(self):
        self.reset()
        return self.take(self.n)


STREAM_PART_BYTES = 32 * 2 ** 20   # raw bytes of one part of a shard read lazily (an NpyFile, a StreamTable)
PART_RATIO = 1.40      # text bytes per raw byte at most: base64 (4/3) of zlib (at most raw + 0.03 %) and the header


def raw_bytes(arrays, tables):
    """The raw bytes of a shard's parts (arrays' bytes; tables' memory, strings included)."""
    n = sum(int(np.asarray(a).nbytes) if not hasattr(a, "nbytes") else int(a.nbytes) for a in arrays.values())
    for df in tables.values():
        n += int(df.nbytes) if isinstance(df, StreamTable) else int(df.memory_usage(index=False, deep=True).sum())
    return n


def n_parts(raw):
    """Parts of a shard of `raw` bytes cut up front: 1 when its text fits FILE_MAX_MB at PART_RATIO, else enough parts
    for 90 % of the limit each."""
    limit = FILE_MAX_MB * 2 ** 20
    return 1 if raw * PART_RATIO <= 0.9 * limit else int(math.ceil(raw * PART_RATIO / (0.9 * limit)))


def _place(base, r):
    """The path of volume-relative r under base, its folder made."""
    p = os.path.join(base, *r.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def write_shard(base, rel, run, kind, arrays, tables, meta):
    """Writes one shard under `base` and returns [(volume-relative path, bytes)]: one file, or <path>.part<k>.js files
    (the tables' rows and the arrays' first axis cut evenly; header 'part': {k, of}) when its raw bytes do not fit
    FILE_MAX_MB at PART_RATIO, or its text turned out larger. Each part is encoded and written before the next, so the
    text of a large shard is never held whole (R3 of the review: memory)."""
    sid = rel[:-3]
    limit = FILE_MAX_MB * 2 ** 20
    raw = raw_bytes(arrays, tables)
    k = n_parts(raw)
    if any(isinstance(x, (NpyFile, StreamTable)) for x in list(arrays.values()) + list(tables.values())):
        k = max(k, int(math.ceil(raw / STREAM_PART_BYTES)))     # read lazily: parts of at most this raw size
    if k == 1:
        arrays = {n: (x[:] if isinstance(x, NpyFile) else x) for n, x in arrays.items()}     # read whole: small
        tables = {n: (t.all() if isinstance(t, StreamTable) else t) for n, t in tables.items()}
        p = _place(base, rel)
        size = write_text(p, sid, encode_pieces(sid, run, kind, arrays, tables, meta))
        if size <= limit:
            return [(rel, size)]
        common.remove_file(p)
        k = int(math.ceil(size / (0.9 * limit)))
    while True:
        res = []
        for t0 in tables.values():
            if isinstance(t0, StreamTable):
                t0.reset()
        for i in range(k):
            a = {n: x[slice(*_split_rows(x.shape[0], k)[i])] if x.ndim else x for n, x in arrays.items()}
            t = {n: (df.take(int(np.diff(_split_rows(len(df), k)[i])[0])) if isinstance(df, StreamTable) else
                     df.iloc[slice(*_split_rows(len(df), k)[i])]) for n, df in tables.items()}
            r = f"{sid}.part{i + 1}.js"
            p = _place(base, r)
            size = write_text(p, r[:-3], encode_pieces(r[:-3], run, kind, a, t, meta, part=(i + 1, k)))
            del a, t                        # (an NpyFile is read part by part: a[rows] reads those rows only)
            res.append((r, size))
            if size > limit and k <= 4096:
                break
        else:
            return res
        for r, _n in res:                   # a part above the limit: cut again into twice as many parts
            common.remove_file(os.path.join(base, *r.split("/")))
        k *= 2


def shard_texts(rel, run, kind, arrays, tables, meta):
    """[(volume-relative path, text)] of one shard (write_shard's files as texts; tests)."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        res = []
        for r, _n in write_shard(d, rel, run, kind, arrays, tables, meta):
            with open(os.path.join(d, *r.split("/")), encoding="ascii") as fh:
                res.append((r, fh.read()))
        return res


# ----------------------------------------------------------------------------- run identity (R13)
def run_id(out):
    """The run id of the explorer files (R13): surfaces.run_id's record - the sorted (stage, version, contract,
    options) of the stamps and the data_digest columns of the gene and drug-dose key tables, first 16 hex characters
    - over the stamps of the stages before explorer (its own stamp left out, so the id a finished explorer recorded
    equals the id of its inputs: cli's stale check), with the plate labels of --exclude-plates replaced by plate keys
    and the vehicle option by the drug keys the stamp's vehicle record selects (label-free and rule-free: A1, A6,
    D4)."""
    d = os.path.join(out, "stages")
    recs = []
    plate_of = drug_of = None
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not f.endswith(".json") or f == "explorer.json":
            continue
        st = surfaces.read_json_strict(os.path.join(d, f))
        opts = st.get("options")
        if isinstance(opts, dict) and any(k in opts for k in surfaces.PLATE_OPTIONS):
            if plate_of is None:
                try:
                    pl = keys.read(out, "plate", ["plate", "plate_label"])
                    plate_of = dict(zip(pl["plate_label"].astype(str), pl["plate"].astype(int)))
                except keys.KeysMissing:
                    plate_of = {}
            opts = surfaces._label_free_options(opts, plate_of)
        veh = st.get("vehicle") if isinstance(st.get("vehicle"), dict) else None
        if isinstance(opts, dict) and ("vehicle" in opts or veh is not None):
            if drug_of is None:
                try:
                    dr = keys.read(out, "drug", ["drug_rank", "drug"])
                    drug_of = dict(zip(dr["drug"].astype(str), dr["drug_rank"].astype(int)))
                except keys.KeysMissing:
                    drug_of = {}
            # the vehicle as the drug keys it selects (the stamp's vehicle record), whatever rule or label named it
            matched = (veh or {}).get("matched")
            if isinstance(matched, list):
                v = sorted(f"drug:{drug_of[m]}" if m in drug_of else str(m) for m in matched)
            else:
                v = opts.get("vehicle")
                v = f"drug:{drug_of[v]}" if isinstance(v, str) and v in drug_of else v
            opts = dict(opts, vehicle=v)
        recs.append([st.get("stage"), st.get("version"), st.get("contract"), opts])
    recs.sort(key=lambda r: json.dumps(r, sort_keys=True, default=str))
    h = hashlib.sha256(json.dumps(recs, sort_keys=True, default=str).encode("utf-8"))
    for ent in ("gene", "dd"):
        try:
            dig = keys.read(out, ent, ["data_digest"])["data_digest"].astype(str).tolist()
        except keys.KeysMissing:
            dig = []
        h.update(("\n".join(dig)).encode("utf-8"))
    return h.hexdigest()[:16]


def assets_sha(app_dir=APP_DIR):
    """sha256 over tahoemap/explorer_app/** (paths and bytes); None when the folder is missing."""
    if not os.path.isdir(app_dir):
        return None
    h = hashlib.sha256()
    for root, dirs, files in os.walk(app_dir):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(root, f)
            h.update(os.path.relpath(p, app_dir).replace(os.sep, "/").encode("utf-8") + b"\0")
            with open(p, "rb") as fh:
                h.update(fh.read().replace(b"\r\n", b"\n"))
    return h.hexdigest()


# ----------------------------------------------------------------------------- sources (step A)
class Source:
    """One routed source file of the run: its route, FileSpec and OUT-relative path."""

    def __init__(self, route, spec, rel):
        self.route, self.spec, self.rel = route, spec, rel
        self.part = ED.part_name(rel) if ("*" in route.src or "{" in route.src) else route.part

    def __repr__(self):
        return f"Source({self.rel} -> {self.route.kind}:{self.part})"


def _p(out, rel):
    return os.path.join(out, *rel.split("/"))


def _walk_rel(root):
    res = []
    for r, ds, fs in os.walk(root):
        ds.sort()
        for f in sorted(fs):
            res.append(os.path.relpath(os.path.join(r, f), root).replace(os.sep, "/"))
    return res


def _stamped(out, stage):
    return common.read_stamp(out, stage) is not None


def stage_infos(out, stage):
    """{part: info} of a stage's info.json files: {"": <stage folder>/info.json} for a stage of one folder; for a
    stage with parts (xref: contract 2.2, one folder per part) {part: <stage folder>/<part>/info.json} of every part
    its info.json lists under 'parts' (the part's record there when its own file is absent). The thresholds in effect
    and the parameters of a part are in the part's file (R5, 70-surfaces 6.3)."""
    d = common.STAGE_DIRS.get(stage)
    if not d:
        return {}
    top = common.read_json(_p(out, f"{d}/info.json"))
    if not isinstance(top, dict):
        return {}
    parts = top.get("parts")
    if not isinstance(parts, dict) or not parts:
        return {"": top}
    res = {}
    for part in sorted(parts):
        rec = common.read_json(_p(out, f"{d}/{part}/info.json"))
        if not isinstance(rec, dict):
            rec = parts[part] if isinstance(parts[part], dict) else {}
        res[str(part)] = rec
    return res


def source_files(out):
    """[(rel, FileSpec)] of every file of the source stages under OUT (converted, stamped stages only)."""
    res = []
    seen = set()
    for stage in ED.SOURCE_STAGES:
        if stage not in common.STAGES or not common.is_converted(stage) or not _stamped(out, stage):
            continue
        d = _p(out, common.STAGE_DIRS[stage])
        if not os.path.isdir(d):
            continue
        for r in _walk_rel(d):
            rel = f"{common.STAGE_DIRS[stage]}/{r}"
            if rel in seen or rel.endswith((".tmp", ".old")):
                continue
            try:
                s = schema.spec_for(rel)
            except schema.SchemaError:
                s = None
            if s is None or s.stage != stage:
                continue
            seen.add(rel)
            res.append((rel, s))
    return res


ROW_DTYPE_BYTES = {"bool": 1, "int8": 1, "uint8": 1, "int16": 2, "uint16": 2, "float16": 2, "int32": 4,
                   "uint32": 4, "float32": 4, "int64": 8, "uint64": 8, "float64": 8}
MEM_STRING_BYTES = 64                      # a string or list cell in pandas (object pointer and a short str)


def mem_row_bytes(spec):
    """Bytes of one row of a table FileSpec in pandas: its stored columns (legacy ones left out) by dtype."""
    n = 0
    for c in spec.columns:
        if ED.is_legacy(c) or c.name == "*":
            continue
        n += ROW_DTYPE_BYTES.get(c.dtype, MEM_STRING_BYTES)
    return max(n, 8)


def _key_col_values(df, col):
    v = df[col]
    if v.dtype == object:
        v = pd.to_numeric(v)
    return v.to_numpy(dtype=np.int64, na_value=-1) if hasattr(v, "to_numpy") else np.asarray(v, dtype=np.int64)


def unrouted_reason(spec):
    """(form, reason) of a source file that no part shows because it holds no data unit to show (R19, A5): 'text'
    for the text kinds (README, signatures, notes, pages); 'legacy' when every unit other than run facts and text is
    a legacy unit (contract 7.2: kept under its old name for the readers its definition names, until they land;
    integration removes it); 'run_fact' when every unit is a run fact or text."""
    units = [c for c in spec.columns if c.role not in ("run_fact", "text")]
    if spec.kind in ED.TEXT_KINDS:
        return "text", f"text file ({spec.kind}): no data unit"
    legacy_file = str(spec.definition).lstrip().startswith("legacy:")
    if legacy_file or (units and all(ED.is_legacy(c) for c in units)):
        d = str(spec.definition if legacy_file else units[0].definition).lstrip()[len("legacy:"):]
        readers = re.split(r"[.;]", d, maxsplit=1)[0].strip()
        return "legacy", (f"legacy units only (contract 7.2): written under their e1e107c names for the legacy "
                          f"readers {readers or '(not named)'} until those land; integration removes them")
    if not units:
        roles = sorted({c.role for c in spec.columns})
        return "run_fact", f"run facts only (roles {', '.join(roles)}): no data unit"
    return "unrouted", "no route (a schema without routes for this file)"


REST = -1                   # the file key of a kind's rest file (links.data_path(kind, -1 x block))
REST_KINDS = ("g", "xg", "x", "p", "l", "m", "dr", "cs", "xu")
REST_TEXT = ("the rows of the kind's tables whose key no key table lists, or that have no key (A4); written in "
             "every run, empty when every row has a file")


# ----------------------------------------------------------------------------- the builder
class Builder:
    """The explorer of one run, built in OUT/explorer.tmp/."""

    def __init__(self, out, opts):
        self.out = out
        self.opts = opts
        self.memory_gb = float(getattr(opts, "memory_gb", None) or common.memory_gb_default())
        self.line_dd = bool(getattr(opts, "line_dd", False))
        self.site = links.site_url(getattr(opts, "site_url", None))
        self.data_url = getattr(opts, "data_url", None)
        self.pages_max_mb = float(getattr(opts, "pages_max_mb", None) or PAGES_MAX_MB)
        self.tmp = _p(out, ROOT) + ".tmp"
        self.run = run_id(out)
        self.dims = common.dims_of(out)
        self.G, self.D, self.L = int(self.dims.G), int(self.dims.D), int(self.dims.L)
        self.written = {}            # (family, rel) -> bytes
        self.counts = {}             # source rel -> [rows or slices written, rows expected]
        self.have = {}               # kind -> file keys of the key tables (kinds with a rest file)
        self.key_span = {}           # kind -> (lowest, highest) entity key of its files
        self.absent = []
        self.nan_counts = {}
        self.clipped = {}
        self.warnings = []
        self.pool = cf.ThreadPoolExecutor(max_workers=3)
        self.pending = []
        self.pending_bytes = 0       # raw bytes of the shards queued in the writer pool
        self.self_checked = {"files": 0, "of": 0, "problems": []}
        self.moves = []
        self.copied = {}             # OUT path of a copied run text -> its web path
        self._filter_cache = {}
        self.filter_blocks = {}      # kind -> (files per block, blocks) of passes with tables read with a row filter

    # -- keys and maps
    def step_a(self):
        out = self.out
        kg = keys.read(out, "gene")
        self.genes = kg
        self.dds = keys.read(out, "dd")
        self.drugs = keys.read(out, "drug")
        self.lines = keys.read(out, "line")
        self.plates = keys.read(out, "plate")
        self.wells = keys.read(out, "well")
        try:
            self.vps = keys.read(out, "vp")
        except keys.KeysMissing:
            self.vps = pd.DataFrame({"vp": [], "plate": []})
        try:
            self.profiles = keys.read(out, "profile", ["profile", "w"])
        except keys.KeysMissing:
            self.profiles = pd.DataFrame({"profile": [], "w": []})
        self.DR, self.P = len(self.drugs), len(self.plates)
        self.plate_of_w = self.wells.sort_values("w")["plate"].to_numpy(np.int64)
        self.plate_of_vp = self.vps.sort_values("vp")["plate"].to_numpy(np.int64) if len(self.vps) else \
            np.zeros(0, np.int64)
        self.w_of_profile = self.profiles.sort_values("profile")["w"].to_numpy(np.int64) if len(self.profiles) else \
            np.zeros(0, np.int64)
        self.drug_of_dd = self.dds.sort_values("dd")["drug_rank"].to_numpy(np.int64)
        mp = _p(out, "graph/modules.parquet")
        self.modules = np.sort(pd.read_parquet(mp, columns=["module"])["module"].to_numpy(np.int64)) \
            if os.path.exists(mp) else np.zeros(0, np.int64)
        lp = _p(out, "comparisons/line_sets.parquet")
        self.n_cset = int(pd.read_parquet(lp, columns=["cset"])["cset"].max() + 1) if os.path.exists(lp) else 0
        up = _p(out, "xref/genotype/units.parquet")
        self.n_units = int(len(pd.read_parquet(up, columns=["geno_unit"]))) if os.path.exists(up) else 0
        # routes and the run's source files
        sch = schema.load()
        self.routes = ED.route_list()
        if not self.routes:
            raise SystemExit(f"explorer: the routes of the explorer files could not be built ({ED.build_error()})")
        files = source_files(out)
        self.files = files
        by_src = {}
        for r in self.routes:
            by_src.setdefault(r.src, []).append(r)
        self.sources = []
        self.listed = []
        self.text_files = []
        for rel, s in files:
            rts = by_src.get(s.path, [])
            if not rts:
                self.text_files.append((rel, s))
                continue
            for r in rts:
                if r.form == "listed":
                    self.listed.append((rel, s, r))
                else:
                    self.sources.append(Source(r, s, rel))
        present = {rel for rel, _s in files}
        for s in sch.specs:
            if s.stage in ED.SOURCE_STAGES and s.required and not s.when and "*" not in s.path \
                    and "{" not in s.path and common.is_converted(s.stage) and _stamped(out, s.stage) \
                    and s.path not in present and s.kind not in TEXT_FORMS:
                self.absent.append(s.path)
        self.by_kind = {}
        for src in self.sources:
            self.by_kind.setdefault(src.route.kind, []).append(src)
        if os.path.lexists(self.tmp):
            _rmtree(self.tmp)
        os.makedirs(os.path.join(self.tmp, "web", "d"))

    # -- file keys of each kind
    def file_keys(self, kind):
        """[(file key, entity keys)] of a kind: the files and the keys each holds."""
        G = self.G
        if kind in ("g", "xg"):
            nb = (G + BUCKET - 1) // BUCKET
            return [(b, list(range(b * BUCKET, min(G, b * BUCKET + BUCKET)))) for b in range(nb)]
        if kind == "x":
            return [(c, [c]) for c in range(G)]
        if kind in ("p", "y"):
            return [(d, [d]) for d in range(self.D)]
        if kind == "l":
            return [(i, [i]) for i in range(self.L)]
        if kind == "xl":
            return [(0, list(range(self.L)))]
        if kind == "m":
            return [(int(m), [int(m)]) for m in self.modules]
        if kind == "xm":
            return [(0, [int(m) for m in self.modules])]
        if kind in ("dr", "xd"):
            return [(i, [i]) for i in range(self.DR)]
        if kind == "pl":
            return [(i, [i]) for i in range(self.P)]
        if kind == "cs":
            nb = (self.n_cset + ED.CS_BLOCK - 1) // ED.CS_BLOCK
            return [(k, list(range(k * ED.CS_BLOCK, min(self.n_cset, k * ED.CS_BLOCK + ED.CS_BLOCK))))
                    for k in range(nb)]
        if kind == "xu":
            nb = (self.n_units + ED.XU_BLOCK - 1) // ED.XU_BLOCK
            return [(k, list(range(k * ED.XU_BLOCK, min(self.n_units, k * ED.XU_BLOCK + ED.XU_BLOCK))))
                    for k in range(nb)]
        raise ValueError(f"explorer: no file keys for kind {kind}")

    def file_of(self, kind, entity, values):
        """The file key of each entity key (values: numpy int64 array)."""
        v = np.asarray(values, dtype=np.int64)
        if entity == "gene":
            return v // BUCKET if kind in ("g", "xg") else v
        if entity == "dd":
            return self.drug_of_dd[v] if kind == "xd" else v
        if entity in ("drug", "plate", "cset", "geno_unit", "module", "line"):
            if kind in ("xl", "xm"):
                return np.zeros(len(v), np.int64)
            if kind == "cs":
                return v // ED.CS_BLOCK
            if kind == "xu":
                return v // ED.XU_BLOCK
            return v
        if entity == "well":
            return self.plate_of_w[v]
        if entity == "vp":
            return self.plate_of_vp[v]
        if entity == "profile":
            return self.plate_of_w[self.w_of_profile[v]]
        raise ValueError(f"explorer: entity {entity} has no file")

    def axis_keys(self, entity, n):
        """The entity key of each position of an array axis of length n (module axes: the modules in key order)."""
        if entity == "module" and len(self.modules) == n:
            return self.modules
        return np.arange(n, dtype=np.int64)

    # -- writing
    @staticmethod
    def path_of(kind, fk):
        """The path of the file with file key fk (a gene bucket, a block of sets or units: its first key)."""
        first = {"g": BUCKET, "xg": BUCKET, "cs": ED.CS_BLOCK, "xu": ED.XU_BLOCK}.get(kind, 1)
        return links.data_path(kind, int(fk) * first)

    def put(self, family, rel, kind, arrays=None, tables=None, meta=None):
        """Queue one shard for writing: family 'web', 'data' or 'data_dd' (the staging folder of the volumes)."""
        arrays, tables = dict(arrays or {}), dict(tables or {})
        base = os.path.join(self.tmp, "web" if family == "web" else f"_{family}")

        raw = raw_bytes(arrays, tables)
        if raw > SYNC_BYTES:
            # a large shard (a cs file of the random sets, a whole table): written here, one at a time, after the
            # pool is empty (never two large shards in memory at once; 6.7 memory)
            self.drain()
            for r, n in write_shard(base, rel, self.run, kind, arrays, tables, meta):
                self.written[(family, r)] = n
            return

        def job():
            return write_shard(base, rel, self.run, kind, arrays, tables, meta)
        self.pending.append((family, self.pool.submit(job), raw))
        self.pending_bytes += raw
        if len(self.pending) > 12 or self.pending_bytes > PENDING_BYTES:
            self.drain(6)

    def drain(self, keep=0):
        while len(self.pending) > keep or (self.pending and self.pending_bytes > PENDING_BYTES):
            fam, fut, raw = self.pending.pop(0)
            for r, n in fut.result():
                self.written[(fam, r)] = n
            self.pending_bytes -= raw

    def put_text(self, family, rel, text):
        base = os.path.join(self.tmp, "web" if family == "web" else f"_{family}")
        p = os.path.join(base, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        common.replace_file(p + ".tmp", p)
        self.written[(family, rel)] = os.path.getsize(p)

    # -- reading sources
    def table(self, src, key_range=None):
        """Rows of a table source (every stored column but legacy ones): partitioned tables by key range, others
        whole (cached per kind pass)."""
        cols = [c.name for c in src.spec.columns if not ED.is_legacy(c)]
        p = _p(self.out, src.rel)
        if src.spec.kind in ("csv", "tsv"):
            df = pd.read_csv(p, sep="\t" if src.spec.kind == "tsv" else ",", keep_default_na=True)
        elif src.route.side == "xref" and src.rel.split("/")[0] in ("reference", "xref"):
            if xref_registry.covering_use("tahoemap.explorer", src.rel) is None:
                raise SystemExit(f"explorer: no XrefUse covers {src.rel}")
            if key_range is not None and common.read_json(common.parts_path(p)) is not None:
                df = common.read_rows(self.out, src.rel, key_range=key_range)
            else:
                df = xref_registry.read(self.out, src.rel, consumer="tahoemap.explorer")
        elif key_range is not None and common.read_json(common.parts_path(p)) is not None:
            df = common.read_rows(self.out, src.rel, key_range=key_range)
        else:
            df = pd.read_parquet(p)
        keep = [c for c in df.columns if c in cols or "*" in cols]
        missing = [c for c in cols if c != "*" and c not in df.columns and not
                   next(x for x in src.spec.columns if x.name == c).nullable]
        if missing:
            raise SystemExit(f"explorer: {src.rel} has no column {missing[0]}: {src.spec.stage} version "
                             f"{(common.read_stamp(self.out, src.spec.stage) or {}).get('version')}; rerun "
                             f"{src.spec.stage}")
        return df[keep].reset_index(drop=True)

    def array(self, maps, src):
        return maps[src.rel]

    @staticmethod
    def count_key(src):
        """The key of a source's row count: its path; a projection or a y part counted on its own."""
        if src.route.projection or src.route.kind == "y":
            return f"{src.rel}#{src.route.kind}:{src.part}"
        return src.rel

    def note_count(self, src, n):
        c = self.counts.setdefault(self.count_key(src), [0, None])
        c[0] += int(n)

    # -- a pass over the files of kinds keyed by one entity
    def keyed_pass(self, kinds, block_units=None):
        """Writes every file of the kinds: per block of file keys, each source's rows (tables) or slices (arrays)
        for the block are read once and split per file."""
        srcs = [s for k in kinds for s in self.by_kind.get(k, [])]
        if not srcs:
            for k in kinds:
                for fk, ks in self.file_keys(k):
                    self.write_keyed(k, fk, ks, {})
            return
        kind0 = kinds[0]
        fkeys = self.file_keys(kind0)
        if not fkeys:
            return
        nb = len(fkeys)
        per = block_units or nb
        if any(self._filtered(src) for src in srcs if src.spec.kind == "parquet"):
            # tables read with a row filter are scanned once per block: blocks of at least nb / MAX_FILTER_SCANS
            # files, as large as FILTER_BLOCK_GB of the kind's rows and slices allows (6.7 memory and time)
            unit = max(1, self.unit_bytes(kinds, srcs) * max(1, len(fkeys[0][1])))
            per = max(per, min(-(-nb // MAX_FILTER_SCANS), max(1, int(FILTER_BLOCK_GB * 1e9 // unit))))
            self.filter_blocks[kind0] = (per, -(-nb // per))
        whole_tables = {}
        for src in srcs:
            if src.spec.kind != "npy" and not self._partitioned(src) and not self._filtered(src):
                df = self.table(src)
                whole_tables[src.rel] = df
        if kind0 in REST_KINDS and any(s.spec.kind != "npy" and s.route.key for s in srcs):
            # every row of a source is in the explorer (A4): rows whose key no key table lists, or that have no
            # key, go to the kind's rest file, written in every run whatever the rows (inert to flag values)
            self.have[kind0] = np.array(sorted(int(f) for f, _ks in fkeys), dtype=np.int64)
            ents = [x for _f, ks in fkeys for x in ks]
            self.key_span[kind0] = (min(ents), max(ents)) if ents else (0, -1)
            per_blocks = [fkeys[b0:b0 + per] for b0 in range(0, nb, per)] + [[(REST, [])]]
        else:
            per_blocks = [fkeys[b0:b0 + per] for b0 in range(0, nb, per)]
        for blk in per_blocks:
            ent_lo = min(min(ks) for _f, ks in blk if ks) if any(ks for _f, ks in blk) else 0
            ent_hi = max(max(ks) for _f, ks in blk if ks) if any(ks for _f, ks in blk) else -1
            parts = {(k, fk): {} for k in kinds for fk, _ks in blk}
            for src in srcs:
                k = src.route.kind
                if src.spec.kind == "npy":
                    self._slices(src, NpyFile(self.out, src.rel), k, blk, parts, ent_lo, ent_hi)
                else:
                    df = whole_tables.get(src.rel)
                    if df is None:
                        df = self._block_rows(src, blk, k)
                    self._rows(src, df, k, blk, parts)
                    del df
            for k in kinds:
                for fk, ks in blk:
                    self.write_keyed(k, fk, ks, parts[(k, fk)])
            del parts
            self.drain(6)
            _trim()
        self.drain()
        _trim()

    FILTER_MIN_BYTES = 4 * 2 ** 20       # a table not partitioned on its route key and larger in memory than this is
    #                                       read per block of keys with a row filter (never whole)

    def _rest_rows(self, src, kind):
        """The rows of a table read with a row filter whose key no file of the kind's key tables holds: row groups
        whose key statistics lie inside the kind's (contiguous) key span and hold no missing key are skipped; the
        others are read in record batches of SCAN_BATCH rows (memory: one batch)."""
        import pyarrow.parquet as pq
        cols = self._read_cols(src)
        lo, hi = self.key_span[kind]
        got = []
        with pq.ParquetFile(_p(self.out, src.rel)) as pf:       # closed before any rename (Windows)
            md = pf.metadata
            ki = pf.schema_arrow.get_field_index(src.route.key)
            for g in range(md.num_row_groups):
                st = md.row_group(g).column(ki).statistics if ki >= 0 else None
                if kind != "m" and st is not None and st.has_min_max and st.has_null_count and st.null_count == 0 \
                        and lo <= st.min and st.max <= hi:
                    continue
                for b in pf.iter_batches(batch_size=SCAN_BATCH, row_groups=[g], columns=cols):
                    df = b.to_pandas()
                    fk = self.file_of(kind, src.route.entity, _key_col_values(df, src.route.key))
                    keep = ~np.isin(fk, self.have[kind])
                    if keep.any():
                        got.append(df[keep])
            empty = pf.schema_arrow.empty_table().select(cols).to_pandas() if not got else None
        return pd.concat(got, ignore_index=True) if got else empty

    def _filtered(self, src):
        """True for a parquet table not partitioned on its route key (a projection, or rows keyed by another column
        than the partition, e.g. xref/crossref/drug_target_comparisons: test x col rows partitioned by test) whose rows
        take more than FILTER_MIN_BYTES in memory (rows x mem_row_bytes of its FileSpec): read per block of keys with
        a pyarrow row filter, so a pass holds the block's rows only (the memory of 6.7)."""
        if src.spec.kind != "parquet" or self._partitioned(src):
            return False
        key = (src.rel, src.route.key)
        if key not in self._filter_cache:
            import pyarrow.parquet as pq
            with pq.ParquetFile(_p(self.out, src.rel)) as pf:
                n = pf.metadata.num_rows
            self._filter_cache[key] = n * mem_row_bytes(src.spec) > self.FILTER_MIN_BYTES
        return self._filter_cache[key]

    def _partitioned(self, src):
        return src.spec.kind == "parquet" and common.read_json(common.parts_path(_p(self.out, src.rel))) is not None \
            and src.spec.partition == src.route.key

    def _block_rows(self, src, blk, kind):
        ks = [x for _f, kk in blk for x in kk]
        if blk == [(REST, [])] and kind in self.have:
            lo, hi = self.key_span[kind]
            if self._filtered(src):
                return self._rest_rows(src, kind)
            if src.route.entity == "gene" or kind in ("p", "cs", "xu"):     # partitioned: by row-group key spans
                below = self.table(src, key_range=(-2 ** 62, lo - 1))
                above = self.table(src, key_range=(hi + 1, 2 ** 62))
                return pd.concat([below, above], ignore_index=True)
            return self.table(src)
        if not ks:
            return self.table(src).iloc[0:0]
        if self._filtered(src):
            if src.route.side == "xref" and src.rel.split("/")[0] in ("reference", "xref") and \
                    xref_registry.covering_use("tahoemap.explorer", src.rel) is None:
                raise SystemExit(f"explorer: no XrefUse covers {src.rel}")
            cols = self._read_cols(src)
            got = list(scan_rows(_p(self.out, src.rel), cols, src.route.key, int(min(ks)), int(max(ks))))
            return pd.concat(got, ignore_index=True) if got else self._empty(src)
        if kind == "cs" and len(blk) == 1 and self._partitioned(src):
            # one cs file: its rows streamed part by part when the file is written (StreamTable)
            return StreamTable(_p(self.out, src.rel), self._read_cols(src), src.route.key, int(min(ks)),
                               int(max(ks)), mem_row_bytes(src.spec))
        if src.route.entity == "gene" or kind in ("p", "cs", "xu"):
            return self.table(src, key_range=(int(min(ks)), int(max(ks))))
        return self.table(src)

    def unit_bytes(self, kinds, srcs):
        """Bytes one entity key of the kinds brings into a block: its slice of every array (axis length of the
        route), its rows of every table read per block (rows x mem_row_bytes / keys of the entity)."""
        import pyarrow.parquet as pq
        n_keys = {"gene": self.G, "dd": self.D, "line": self.L}
        tot = 0
        for src in srcs:
            if src.spec.kind == "npy":
                a = NpyFile(self.out, src.rel)
                tot += a.nbytes // max(1, a.shape[src.route.axis])
            elif src.spec.kind == "parquet" and (self._partitioned(src) or self._filtered(src)):
                with pq.ParquetFile(_p(self.out, src.rel)) as pf:
                    rows = pf.metadata.num_rows
                tot += rows * mem_row_bytes(src.spec) // max(1, n_keys.get(src.route.entity, self.G))
        return int(tot)

    def _read_cols(self, src):
        """The stored columns of a table source in file order (legacy units left out)."""
        import pyarrow.parquet as pq
        want = {c.name for c in src.spec.columns if not ED.is_legacy(c)}
        with pq.ParquetFile(_p(self.out, src.rel)) as pf:
            names = pf.schema_arrow.names
        return [c for c in names if c in want or "*" in want]

    def _empty(self, src):
        import pyarrow.parquet as pq
        with pq.ParquetFile(_p(self.out, src.rel)) as pf:
            return pf.schema_arrow.empty_table().select(self._read_cols(src)).to_pandas()

    def _rows(self, src, df, kind, blk, parts):
        """The rows of a table for the files of a block, in source order."""
        if isinstance(df, StreamTable):         # one file: every row of the key range, read when written
            parts[(kind, blk[0][0])][src.part] = df
            self.note_count(src, len(df))
            return
        key = src.route.key
        fk = self.file_of(kind, src.route.entity, _key_col_values(df, key)) if len(df) else np.zeros(0, np.int64)
        if kind in self.have:
            fk = np.where(np.isin(fk, self.have[kind]), fk, REST)
        if len(blk) == 1 and len(fk) and bool((fk == blk[0][0]).all()):
            # one file holds every row read (a block of one file): the rows as read, no copy
            parts[(kind, blk[0][0])][src.part] = df.reset_index(drop=True)
            self.note_count(src, len(df))
            return
        order = np.argsort(fk, kind="stable")
        fs = fk[order]
        for f, _ks in blk:
            lo, hi = np.searchsorted(fs, f, "left"), np.searchsorted(fs, f, "right")
            sub = df.iloc[np.sort(order[lo:hi])].reset_index(drop=True)
            parts[(kind, f)][src.part] = sub
            self.note_count(src, len(sub))

    def _slices(self, src, a, kind, blk, parts, ent_lo, ent_hi):
        """The slices of an array for the files of a block: along the route's axis at the files' keys; block kinds
        keep the axis (BLOCK_AXIS), the others drop it."""
        ax = src.route.axis
        n = a.shape[ax]
        akeys = self.axis_keys(src.route.entity, n)
        fk = self.file_of(kind, src.route.entity, akeys)
        want = {f for f, _ks in blk}
        pos = np.nonzero(np.isin(fk, list(want)))[0]
        if len(pos):
            lo, hi = int(pos.min()), int(pos.max()) + 1
            idx = [slice(None)] * a.ndim
            idx[ax] = slice(lo, hi)
            sub = a[tuple(idx)]             # NpyFile: the slice's bytes read into a new array
            if not isinstance(a, NpyFile):
                sub = np.array(sub, copy=True)
        else:
            lo, sub = 0, None
        dt = np.dtype(src.route.dtype) if src.route.dtype else None
        for f, _ks in blk:
            if f == REST:
                continue                    # arrays: positions of their key axes only
            sel = np.nonzero(fk == f)[0]
            if sub is None or not len(sel):
                shp = list(a.shape)
                shp[ax] = 0
                v = np.zeros(shp, dtype=a.dtype)
            else:
                v = np.take(sub, sel - lo, axis=ax)
            if kind not in ED.BLOCK_KINDS:
                if v.shape[ax] != 1:
                    continue
                v = np.take(v, 0, axis=ax)
            if dt is not None and v.dtype != dt:
                with np.errstate(over="ignore", invalid="ignore"):
                    w = v.astype(dt)
                fin = np.isfinite(v)
                nclip = int(np.count_nonzero(fin & ~np.isfinite(w)))
                if nclip:
                    self.clipped.setdefault((kind, f), {})[src.part] = nclip
                v = w
            parts[(kind, f)][src.part] = np.ascontiguousarray(v)
            self.note_count(src, len(sel))

    def write_keyed(self, kind, fk, ks, parts):
        arrays = {k: v for k, v in parts.items() if isinstance(v, np.ndarray)}
        tables = {k: v for k, v in parts.items() if not isinstance(v, np.ndarray)}
        meta = {"entity": self.entity_of(kind), "keys": ks,
                "parts": {s.part: s.rel for s in self.by_kind.get(kind, [])}}
        if fk == REST:
            meta["rest"] = REST_TEXT
            meta["parts"] = {s.part: s.rel for s in self.by_kind.get(kind, []) if s.spec.kind != "npy"}
        if kind == "pl":
            meta["wells"] = [int(w) for w in np.nonzero(self.plate_of_w == fk)[0]]
            meta["vps"] = [int(v) for v in np.nonzero(self.plate_of_vp == fk)[0]]
            prof = np.nonzero(self.plate_of_w[self.w_of_profile] == fk)[0] if len(self.w_of_profile) else []
            meta["profiles"] = [int(p) for p in prof]
        if kind == "xd":
            meta["dds"] = [int(d) for d in np.nonzero(self.drug_of_dd == fk)[0]]
        if kind == "x":
            meta["ddl_value_clipped_float16"] = self.clipped.pop((kind, fk), {})
        fam = "data_dd" if kind == "y" else "data"
        self.put(fam, self.path_of(kind, fk), kind, arrays, tables, meta)

    @staticmethod
    def entity_of(kind):
        return {"g": "gene", "xg": "gene", "x": "gene", "p": "dd", "y": "dd", "l": "line", "xl": "line",
                "m": "module", "xm": "module", "dr": "drug", "xd": "drug", "pl": "plate", "cs": "cset",
                "xu": "geno_unit"}.get(kind, "")

    # -- steps
    def step_b(self):
        """Gene blocks: g/, x/, xr/g/ (arrays read per block of tokens; 6.7)."""
        per_tok = 0
        for s in self.by_kind.get("x", []):
            shp = _npy_shape(_p(self.out, s.rel))
            per_tok += int(np.prod(shp)) // max(1, self.G) * 4
        cols = common.chunk_size(self.memory_gb, max(1, per_tok * 2), self.G, fixed_gb=0.6, share=0.3,
                                 floor=LINE_CHUNK)
        nb_cols = max(BUCKET, (cols // BUCKET) * BUCKET)
        self.keyed_pass(["g"], max(1, nb_cols // BUCKET))
        self.keyed_pass(["x"], nb_cols)
        self.keyed_pass(["xg"], max(1, nb_cols // BUCKET))

    def step_c(self):
        """Drug-dose files p/ in blocks of DD_CHUNK drug-doses (rows of the dd-first arrays)."""
        per_dd = 0
        for s in self.by_kind.get("p", []):
            if s.spec.kind == "npy":
                shp = _npy_shape(_p(self.out, s.rel))
                per_dd += int(np.prod(shp)) // max(1, self.D) * 4
        db = common.chunk_size(self.memory_gb, max(1, per_dd * 2), self.D, fixed_gb=0.6, share=0.2, floor=DD_CHUNK)
        self.keyed_pass(["p"], db)

    def step_d(self):
        """The other keyed files and the whole files."""
        for kind in ("l", "m", "dr", "pl", "cs", "xd", "xl", "xm", "xu"):
            # cs: one file of 100 sets per block (the random sets have G rows each in set_tests_response and
            # set_tests_baseline: a block holds one file's rows; 6.7 memory)
            self.keyed_pass([kind], 1 if kind == "cs" else 8)
        for src in [s for k in ("t", "xv", "xs") for s in self.by_kind.get(k, [])]:
            self.write_whole(src)
        self.drain()

    def write_whole(self, src):
        name = src.part
        rel = links.data_path(src.route.kind, ED.whole_name(src.route, name))
        k = src.spec.kind
        if ED.streamed_whole(src.route):
            # one plate group of the build (1.2 GB at REAL_DIMS): through a memory map, cut by rows into parts
            # encoded one at a time (never loaded or encoded whole); written here, not by the pool
            self.drain()
            base = os.path.join(self.tmp, "_data")
            a = NpyFile(self.out, src.rel)
            for r, n in write_shard(base, rel, self.run, src.route.kind, {name: a}, {}, {"parts": {name: src.rel}}):
                self.written[("data", r)] = n
            self.note_count(src, a.shape[0] if a.ndim else 1)
            return
        if k == "json":
            obj = ED.without_legacy(surfaces.read_json_strict(_p(self.out, src.rel)), src.spec)
            self.put("data", rel, src.route.kind, meta=obj if isinstance(obj, dict) else {"value": obj})
            self.note_count(src, 1)
        elif k == "npy":            # read by rows when written (NpyFile): a large file is cut into parts unread
            a = NpyFile(self.out, src.rel)
            self.put("data", rel, src.route.kind, arrays={name: a}, meta={"parts": {name: src.rel}})
            self.note_count(src, a.shape[0] if a.ndim else 1)
        elif k == "npz":
            with np.load(_p(self.out, src.rel), allow_pickle=False) as z:
                arrs = {f"{name}.{m}": np.array(z[m]) for m in z.files}
            self.put("data", rel, src.route.kind, arrays=arrs, meta={"parts": {name: src.rel}})
            self.note_count(src, 1)
        else:
            df = self.table(src)
            self.put("data", rel, src.route.kind, tables={name: df}, meta={"parts": {name: src.rel}})
            self.note_count(src, len(df))

    def step_e(self):
        """Web meta files, search shards, the cross-reference search terms, the app and the map copy."""
        out = self.out
        # keys.js
        tabs = {}
        for rel, part in ED.KEYS_SOURCES:
            if os.path.exists(_p(out, rel)):
                tabs[part] = pd.read_parquet(_p(out, rel))
        self.put("web", "d/keys.js", "meta", tables=tabs,
                 meta={"tables": {p: r for r, p in ED.KEYS_SOURCES if p in tabs}})
        # search shards
        g = self.genes
        if os.path.exists(_p(out, "tables/genes.parquet")):
            lab = pd.read_parquet(_p(out, "tables/genes.parquet"), columns=["col", "label"])
        else:
            lab = pd.DataFrame({"col": g["col"], "label": g["symbol"]})
        lab = lab.set_index("col")["label"]
        g = g.sort_values("col")
        nk = (self.G + ED.SEARCH_BLOCK - 1) // ED.SEARCH_BLOCK
        for k in range(nk):
            lo, hi = k * ED.SEARCH_BLOCK, min(self.G, (k + 1) * ED.SEARCH_BLOCK)
            sub = g[(g["col"] >= lo) & (g["col"] < hi)]
            t = pd.DataFrame({"col": sub["col"].to_numpy(np.int64),
                              "label": lab.reindex(sub["col"]).astype(object).to_numpy(),
                              "symbol": sub["symbol"].astype(object).to_numpy(),
                              "token_id": sub["token_id"].to_numpy(np.int64),
                              "ensembl_id": sub["ensembl_id"].astype(object).to_numpy(),
                              "gene_key_tie_group": sub["gene_key_tie_group"].to_numpy(np.int64)})
            self.put("web", links.data_path("search", k * ED.SEARCH_BLOCK), "search", tables={"tokens": t},
                     meta={"k": k, "col_lo": lo, "col_hi": hi - 1})
        self.xref_search()
        for name, srcs in ED.META_SOURCES.items():
            tabs = {}
            for rel in srcs:
                p = _p(out, rel)
                if os.path.exists(p):
                    s = schema.spec_for(rel)
                    tabs[ED.part_name(rel)] = self.table(Source(ED.Route(rel, s.stage, "meta", ED.part_name(rel),
                                                                         "whole"), s, rel))
            if tabs:
                self.put("web", f"d/{name}.js", "meta", tables=tabs,
                         meta={"parts": {ED.part_name(r): r for r in srcs if ED.part_name(r) in tabs}})
        self.write_core()
        self.write_docs()
        self.drain()
        self.write_app()
        self.copy_map()
        self.copy_texts()

    def copy_texts(self):
        """The run texts of ED.COPIED_TEXTS (validation/report.md) copied into the web volume as written (shown as
        text; 70-surfaces 6.1)."""
        present = {rel for rel, _s in self.files}
        for rel, web in ED.COPIED_TEXTS.items():
            if rel in present:
                with open(_p(self.out, rel), encoding="utf-8") as fh:
                    self.put_text("web", web, fh.read())
                self.copied[rel] = web

    def xref_search(self):
        """xr/search.js: the distinct string cross-reference values of the gene, drug and line rows, one row per
        (entity, key, field, term) (R1, LOOKUPS-EXPLORER-88). Each source is read by record batches with its key
        columns and string columns only (memory: the distinct terms and one batch)."""
        terms = set()
        for src in self.sources:
            r = src.route
            if r.side != "xref" or r.form != "rows" or r.projection or r.entity not in ("gene", "drug", "line"):
                continue
            scols = [c.name for c in src.spec.columns if c.role == "xref" and c.dtype in ("string", "list<string>")
                     and not ED.is_legacy(c) and not c.label_field]     # labels: searched by label (keys.js)
            if not scols:
                continue
            # pair tables (PairRule): a sided column's value is a term of its own side's key, under one field name
            # for both sides (the order of a pair is not a property of either entity); other columns: both keys
            sided, both = {}, [r.key]
            for pr in (src.spec.pairs or ()):
                if pr.a == r.key:
                    both.append(pr.b)
                for ca, cb in pr.sided:
                    sided[ca] = (pr.a, f"{src.rel}:{ca}|{cb}")
                    sided[cb] = (pr.b, f"{src.rel}:{ca}|{cb}")
            want = list(dict.fromkeys(both + [sided[c][0] for c in scols if c in sided] + scols))
            for df in self._batches(src, want):
                if r.key not in df.columns:
                    break
                for c in scols:
                    if c not in df.columns:
                        continue
                    vals = df[c].to_numpy(dtype=object)
                    kcols, field = ([sided[c][0]], sided[c][1]) if c in sided else (both, f"{src.rel}:{c}")
                    for kc in kcols:
                        if kc not in df.columns:
                            continue
                        for k, v in zip(_key_col_values(df, kc), vals):
                            if v is None or (isinstance(v, float) and math.isnan(v)):
                                continue
                            if _is_listlike(v):
                                v = "; ".join(str(x) for x in v)
                            v = str(v)
                            if v:
                                terms.add((r.entity, int(k), field, v))
        rows = sorted(terms, key=lambda x: (x[0], x[1], x[2], x[3]))     # one row per distinct term
        del terms
        t = pd.DataFrame(rows, columns=["entity", "key", "field", "term"])
        self.put("data", "xr/search.js", "xsearch", tables={"terms": t}, meta={"n_terms": len(t)})

    def _batches(self, src, cols):
        """The rows of a table source with the columns `cols` it has, in record batches (csv and tsv whole)."""
        p = _p(self.out, src.rel)
        if src.route.side == "xref" and src.rel.split("/")[0] in ("reference", "xref") and \
                xref_registry.covering_use("tahoemap.explorer", src.rel) is None:
            raise SystemExit(f"explorer: no XrefUse covers {src.rel}")
        if src.spec.kind in ("csv", "tsv"):
            df = pd.read_csv(p, sep="\t" if src.spec.kind == "tsv" else ",", keep_default_na=True)
            yield df[[c for c in cols if c in df.columns]]
            return
        import pyarrow.parquet as pq
        with pq.ParquetFile(p) as pf:
            have = [c for c in cols if c in pf.schema_arrow.names]
            for b in pf.iter_batches(batch_size=SCAN_BATCH, columns=have):
                yield b.to_pandas()

    def write_core(self):
        out = self.out
        stages = {}
        params = {}
        for st in common.STAGES:
            s = common.read_stamp(out, st)
            if s is None or st == "explorer":
                continue
            stages[st] = {"version": s.get("version"), "contract": s.get("contract"), "options": s.get("options"),
                          "vehicle": s.get("vehicle")}
            infos = stage_infos(out, st)
            if "" in infos and isinstance(infos[""].get("parameters"), dict):
                params[st] = infos[""]["parameters"]
            sub = {p: i["parameters"] for p, i in infos.items() if p and isinstance(i.get("parameters"), dict)}
            if sub:
                params[st] = sub          # a stage with parts (xref): {part: its info.json parameters}
        ti = common.read_json(_p(out, "tables/info.json")) or {}
        lzt = ti.get("line_z_threshold")
        rows = {}
        for src in self.sources:
            if src.spec.kind in ("parquet", "csv", "tsv") and not src.route.projection and not src.spec.certified_by \
                    and src.spec.stage in ED.NUMERIC_SOURCES and "/flags/" not in "/" + src.rel:   # numeric tables
                c = self.counts.get(src.rel)
                if c is not None:
                    rows[src.rel] = int(c[0])
        veh = (common.read_stamp(out, "effects") or {}).get("vehicle") or {}
        meta = {"dims": {k: int(getattr(self.dims, k)) for k in common.DIM_NAMES if hasattr(self.dims, k)},
                "run": self.run, "stages": stages, "parameters": params,
                "line_z_threshold": {"value": lzt, "source": "tables/info.json line_z_threshold"} if lzt is not None
                else "not recorded",
                "modules": [int(m) for m in self.modules], "rows": rows, "inputs_absent": sorted(self.absent),
                "vehicle_rule": f"{veh.get('rule')} {veh.get('value')}", "explorer_version": VERSION}
        self.put("web", "d/core.js", "meta", meta=meta)

    def write_docs(self):
        sch = schema.load()
        cols, files = [], []
        for s in sch.specs:
            if s.stage not in ED.SOURCE_STAGES and s.package != ED.PACKAGE:
                continue
            files.append((s.path, s.stage, s.definition))
            for c in s.columns:
                cols.append((s.path, c.name, c.dtype, c.role, c.unit, c.definition))
        texts = []
        for f in DOC_FILES:
            p = os.path.join(CODE_ROOT, "docs", f)
            if os.path.isfile(p):
                with open(p, encoding="utf-8") as fh:
                    texts.append((f, fh.read()))
        self.put("web", "d/docs.js", "meta",
                 tables={"cols": pd.DataFrame(cols, columns=["path", "column", "dtype", "role", "unit",
                                                             "definition"]),
                         "files": pd.DataFrame(files, columns=["path", "stage", "definition"]),
                         "texts": pd.DataFrame(texts, columns=["name", "text"])},
                 meta={"n_cols": len(cols)})

    def write_files(self):
        """d/files.js: every source file with its route; the listed ones with bytes and reason (R19)."""
        rows = []
        dims = common.REAL_DIMS
        sch = schema.load()
        for src in self.sources:
            c = self.counts.get(self.count_key(src), [0])[0]
            flagged = "/flags/" in "/" + src.rel
            xside = src.spec.stage in ED.XREF_SOURCES                  # cross-reference rows: matched by rules
            n = int(c) if src.spec.kind != "json" else -1
            rows.append((src.rel, src.spec.stage, os.path.getsize(_p(self.out, src.rel)), src.route.kind, src.part,
                         src.route.form + (" (projection)" if src.route.projection else ""),
                         -1 if (flagged or xside or src.spec.certified_by) else n, n if flagged and not xside else -1,
                         n if xside and not flagged else -1, "", -1))
        for rel, s, r in self.listed:
            shp = _npy_shape(_p(self.out, rel)) if rel.endswith(".npy") else None
            rb = ED.file_real_bytes(s, sch.axes, dims, shp) if s.kind == "npy" else None     # this file's own bytes
            rows.append((rel, s.stage, os.path.getsize(_p(self.out, rel)), "", r.part, "listed", -1, -1, -1,
                         ED.listed_reason(rel, rb), int(rb or -1)))
        for rel, s in self.text_files:
            if rel in self.copied:          # shown as text: a copy in the web volume
                rows.append((rel, s.stage, os.path.getsize(_p(self.out, rel)), "web", self.copied[rel], "copy", -1,
                             -1, -1, "", -1))
                continue
            form, reason = unrouted_reason(s)
            rows.append((rel, s.stage, os.path.getsize(_p(self.out, rel)), "", "", form, -1, -1, -1, reason, -1))
        rows.sort(key=lambda r: r[0])
        t = pd.DataFrame(rows, columns=["path", "stage", "bytes", "kind", "part", "form", "rows", "flag_rows",
                                        "xref_rows", "reason", "real_bytes"])
        self.put("web", "d/files.js", "meta", tables={"files": t},
                 meta={"n_files": len(t), "n_listed": int((t["form"] == "listed").sum())})
        self.drain()

    def write_flags(self):
        """d/flags.js: the registry entry of every flag id that occurs (files present or ids in flag_ids cells),
        with the thresholds in effect of the producing stage."""
        reg = F.registry()
        ids = set()
        for rel, _s in self.files:
            if "/flags/" in "/" + rel:
                stem = os.path.basename(rel).rsplit(".", 1)[0]
                stem = stem[:-7] if stem.endswith("_record") else stem
                if stem in reg:
                    ids.add(stem)
        th = {}
        for st in common.STAGES:
            for _part, info in sorted(stage_infos(self.out, st).items()):
                if isinstance(info.get("flag_thresholds"), dict):
                    th.update({k: v for k, v in info["flag_thresholds"].items()})
        ent = {}
        for i in sorted(ids):
            e = reg[i]
            ent[i] = {"level": list(e.level), "stage": e.stage, "rule": e.rule, "template": getattr(e, "template", ""),
                      "source": getattr(e, "source", ""), "thresholds": th.get(i)}
        self.put("web", "d/flags.js", "meta", meta={"ids": ent})
        self.drain()

    def write_app(self):
        """The page files from tahoemap/explorer_app (LOOKUPS-EXPLORER-112): index.html, app.css, app.js joined from
        js/*.js in name order; without the app folder an index.html that says so."""
        idx, css, jsd = (os.path.join(APP_DIR, f) for f in ("index.html", "app.css", "js"))
        if not os.path.isfile(idx):
            self.put_text("web", "index.html", MISSING_APP_HTML)
            return "tahoemap/explorer_app is missing: index.html says so; every data file is written"
        with open(idx, encoding="utf-8") as fh:
            self.put_text("web", "index.html", fh.read())
        if os.path.isfile(css):
            with open(css, encoding="utf-8") as fh:
                self.put_text("web", "app.css", fh.read())
        parts = []
        for f in sorted(os.listdir(jsd)) if os.path.isdir(jsd) else []:
            if f.endswith(".js"):
                with open(os.path.join(jsd, f), encoding="utf-8") as fh:
                    parts.append(f"// ---- {f}\n" + fh.read().rstrip("\n") + "\n")
        self.put_text("web", "app.js", "".join(parts))
        return f"app files copied from tahoemap/explorer_app ({len(parts)} script files joined into app.js)"

    def copy_map(self):
        """The map page and its gene_map_data/ folder in web/map/, with D["stamp"]["explorer_base"] = "../" set
        through the data object (70-surfaces 6.5; request map--1); index.json gets the rewritten file's bytes and
        sha256."""
        src = _p(self.out, "map")
        page = os.path.join(src, "gene_map.html")
        if not os.path.isfile(page):
            return
        from . import html_map
        dst = os.path.join(self.tmp, "web", "map")
        os.makedirs(os.path.join(dst, "gene_map_data"), exist_ok=True)
        idxp = os.path.join(src, "gene_map_data", "index.json")
        index = surfaces.read_json_strict(idxp) if os.path.isfile(idxp) else None
        with open(page, encoding="utf-8") as fh:
            text = fh.read()
        m = TM_DATA.search(text)
        if m is not None:
            obj = json.loads(m.group(2))
            obj.setdefault("stamp", {})["explorer_base"] = "../"
            block = _map_json(html_map, obj).replace("<", "\\u003c")
            text = text[:m.start(2)] + block + text[m.end(2):]
        self.put_text("web", "map/gene_map.html", text)
        for f in sorted(os.listdir(os.path.join(src, "gene_map_data"))) if os.path.isdir(
                os.path.join(src, "gene_map_data")) else []:
            if f == "index.json":
                continue
            with open(os.path.join(src, "gene_map_data", f), encoding="utf-8") as fh:
                t = fh.read()
            if f.startswith("part_") and index is not None and m is None:
                rec = next((r for r in index.get("parts", []) if r.get("file", "").endswith(f)), None)
                if rec is not None and "stamp" in (rec.get("keys") or []):
                    mm = tsf_reader.CALL.match(t)
                    args = json.loads("[" + mm.group(2) + "]")
                    args[-1].setdefault("stamp", {})["explorer_base"] = "../"
                    t = f"{mm.group(1)}({args[0]}, " + _map_json(html_map, args[-1]) + ");\n"
            self.put_text("web", f"map/gene_map_data/{f}", t)
        if index is not None:
            for key in ["page", "xref"] + [None]:
                recs = [index.get(key)] if key else index.get("parts", [])
                for r in recs:
                    if not r:
                        continue
                    rel = r["file"] if r["file"].startswith("gene_map_data/") or r["file"] == "gene_map.html" \
                        else r["file"]
                    p = os.path.join(dst, *rel.split("/"))
                    if os.path.isfile(p):
                        r["bytes"] = os.path.getsize(p)
                        r["sha256"] = _sha(p)
            self.put_text("web", "map/gene_map_data/index.json", json.dumps(index, indent=1, sort_keys=True) + "\n")

    def step_f(self):
        """--with-line-dd: y/ files, per drug-dose slices of the per-line tensor with every twin (DDL_lfc, _W0, _raw,
        DDL_z, _unscaled: G x L float16 each; D1) in blocks of drug-doses."""
        if not self.line_dd:
            return
        srcs = []
        for rel, part in ED.LINE_DD.items():
            if os.path.exists(_p(self.out, rel)):
                s = schema.spec_for(rel)
                srcs.append(Source(ED.Route(rel, s.stage, "y", part, "slice", "dd", axis=1, dtype=ED.DDL_STORED),
                                   s, rel))
        if not srcs:
            return
        bpu = self.G * self.L * Y_BYTES * len(srcs)
        ddb = common.chunk_size(self.memory_gb, bpu, self.D, fixed_gb=0.4, share=0.5)
        self.by_kind["y"] = srcs
        self.keyed_pass(["y"], max(1, ddb))

    # -- step G
    def check_counts(self):
        """Rows per source part equal the source rows; slices along the routed axis equal its length."""
        probs = []
        self.complete = {}
        for src in self.sources:
            if src.route.kind in ("t", "xv", "xs"):
                self.complete.setdefault(src.rel, {"views": {}})["views"][f"{src.route.kind}:{src.part}"] = [1, 1]
                continue
            c = self.counts.get(self.count_key(src), [0])[0]
            if src.spec.kind == "npy":
                want = _npy_shape(_p(self.out, src.rel))[src.route.axis]
            elif src.spec.kind in ("csv", "tsv"):
                want = len(pd.read_csv(_p(self.out, src.rel), usecols=[0]))
            else:
                import pyarrow.parquet as pq
                want = pq.ParquetFile(_p(self.out, src.rel)).metadata.num_rows
            self.complete.setdefault(src.rel, {"views": {}})["views"][f"{src.route.kind}:{src.part}"] = [int(want),
                                                                                                       int(c)]
            if int(c) != int(want):
                probs.append(f"{src.rel} ({src.route.kind}:{src.part}): {c} rows or slices written, {want} in the "
                             "source")
        if probs:
            raise SystemExit(f"explorer: the files do not hold every row of their sources (A4); all {len(probs)}:\n"
                             + "\n".join(f"  {x}" for x in probs))

    def size_guard(self):
        web = sum(n for (f, _r), n in self.written.items() if f == "web")
        lim = self.pages_max_mb * 2 ** 20
        self.web_bytes_before_moves = web
        if web <= lim:
            return
        for (f, r), n in sorted(self.written.items()):
            if web <= lim:
                break
            if f != "web" or not r.startswith(MOVES) or r == links.data_path("search", 0):
                continue
            src = os.path.join(self.tmp, "web", *r.split("/"))
            dst = os.path.join(self.tmp, "_data", *r.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.replace(src, dst)
            del self.written[(f, r)]
            self.written[("data", r)] = n
            self.moves.append({"part": r, "from": "web", "to": "data_1", "bytes_freed": n})
            web -= n
        if web > lim:
            raise SystemExit(f"explorer: the web volume holds {web / 2 ** 20:.1f} MiB after moving every movable part "
                             f"(limit {self.pages_max_mb:g} MiB)")

    def cut_volumes(self):
        """The data files sorted by path cut into volumes of at most DATA_VOLUME_MAX_MB MiB (a file never spans
        two volumes)."""
        lim = DATA_VOLUME_MAX_MB * 2 ** 20
        vols = []
        for fam, prefix in (("data", "data"), ("data_dd", "data_dd")):
            files = sorted((r, n) for (f, r), n in self.written.items() if f == fam)
            k, cur, size = 0, [], 0
            groups = []
            for r, n in files:
                if cur and size + n > lim:
                    groups.append(cur)
                    cur, size = [], 0
                cur.append((r, n))
                size += n
            if cur:
                groups.append(cur)
            if not groups and fam == "data":
                groups = [[]]
            for g in groups:
                k += 1
                name = f"{prefix}_{k}"
                for r, n in g:
                    s = os.path.join(self.tmp, f"_{fam}", *r.split("/"))
                    d = os.path.join(self.tmp, name, *r.split("/"))
                    os.makedirs(os.path.dirname(d), exist_ok=True)
                    os.replace(s, d)
                os.makedirs(os.path.join(self.tmp, name), exist_ok=True)
                vols.append({"name": name, "family": fam, "files": [r for r, _n in g]})
            _rmtree(os.path.join(self.tmp, f"_{fam}"))
        self.volumes = vols
        return vols

    def finish(self):
        """Manifests, d/volumes.js, d/hosts.js, d/paths.js, READMEs, manifest.json."""
        vols = self.volumes
        man = {"format": 2, "run": self.run, "version": VERSION, "assets_sha": assets_sha(), "volumes": {},
               "moves": self.moves, "complete": False}
        vrecs = []
        for v in vols:
            root = os.path.join(self.tmp, v["name"])
            self._readme(root, v["name"], v["files"])
            recs, sha = self._manifest(root)
            man["volumes"][v["name"]] = recs
            files = sorted(v["files"])
            vrecs.append({"name": v["name"], "first": files[0] if files else "", "last": files[-1] if files else "",
                          "files": len(files), "bytes": int(sum(r["bytes"] for r in recs)), "manifest_sha256": sha})
        hosts = {"web": self.site or ""}
        rep = links.github_repo()
        for v in vols:
            if self.data_url:
                hosts[v["name"]] = links.data_volume_url(v["name"], self.data_url) or ""
            elif rep:       # <owner>/<repo>-data-<k>: the repositories export and its publish scripts create
                hosts[v["name"]] = links.data_volume_url(v["name"], repo=rep)
            else:
                hosts[v["name"]] = f"../{v['name']}/"
        web = os.path.join(self.tmp, "web")
        self.put_text("web", "d/paths.js", "TAHOE_PATHS(" + json.dumps({"paths": P}, sort_keys=True) + ");\n")
        self.put_text("web", "d/volumes.js", "TAHOE_VOLUMES(" + json.dumps(vrecs, sort_keys=True) + ");\n")
        self.put_text("web", "d/hosts.js", "TAHOE_HOSTS(" + json.dumps({"hosts": hosts}, sort_keys=True) + ");\n")
        self._readme(web, "web", [r for (f, r) in self.written if f == "web"])
        recs, _sha_w = self._manifest(web)
        man["volumes"]["web"] = recs
        self.check_limits(man)
        man["complete"] = True
        common.write_json(man, os.path.join(self.tmp, "manifest.json"))
        return man, vrecs

    def _readme(self, root, name, files):
        if name == "web":
            text = WEB_README
        else:
            kinds = sorted({f.split("/")[0] if not f.startswith("xr/") else "/".join(f.split("/")[:2])
                            for f in files})
            text = DATA_README.format(name=name, n=len(files), kinds=", ".join(kinds) or "none")
        os.makedirs(root, exist_ok=True)
        with open(os.path.join(root, "README.md"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)

    def _manifest(self, root):
        recs = []
        for r in _walk_rel(root):
            if r == "MANIFEST.tsv":
                continue
            p = os.path.join(root, *r.split("/"))
            recs.append({"path": r, "bytes": os.path.getsize(p), "sha256": _sha(p)})
        lines = ["path\tbytes\tsha256"] + [f"{x['path']}\t{x['bytes']}\t{x['sha256']}" for x in recs]
        mp = os.path.join(root, "MANIFEST.tsv")
        with open(mp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(lines) + "\n")
        return recs, _sha(mp)

    def check_limits(self, man):
        probs = []
        for vol, recs in man["volumes"].items():
            per_dir = {}
            for r in recs:
                if len(r["path"]) > MAX_PATH:
                    probs.append(f"{vol}/{r['path']}: path of {len(r['path'])} characters (limit {MAX_PATH})")
                if r["bytes"] > FILE_MAX_MB * 2 ** 20:
                    probs.append(f"{vol}/{r['path']}: {r['bytes'] / 2 ** 20:.1f} MiB (limit {FILE_MAX_MB} MiB)")
                elif r["bytes"] > FILE_WARN_MB * 2 ** 20:
                    self.warnings.append(f"{vol}/{r['path']}: {r['bytes'] / 2 ** 20:.1f} MiB")
                d = r["path"].rsplit("/", 1)[0] if "/" in r["path"] else ""
                per_dir[d] = per_dir.get(d, 0) + 1
            for d, n in per_dir.items():
                if n > MAX_ENTRIES:
                    probs.append(f"{vol}/{d}: {n} entries (limit {MAX_ENTRIES})")
        if probs:
            raise SystemExit(f"explorer: limits exceeded; all {len(probs)}:\n" + "\n".join(f"  {x}" for x in probs))

    def self_check(self):
        """Every SELF_CHECK_EVERY-th data file and every web meta file decoded; the parts of the decoded keyed files
        rebuilt from their sources and compared bit for bit (LOOKUPS-EXPLORER-103, -124)."""
        probs = []
        n = 0
        data = sorted(r for (f, r) in self.written if f == "data" and r.endswith(".js"))
        pick = data[::SELF_CHECK_EVERY]
        web = sorted(r for (f, r) in self.written if f == "web" and r.startswith("d/") and r.endswith(".js")
                     and r not in ("d/paths.js", "d/volumes.js", "d/hosts.js"))
        loc = {}
        for v in self.volumes:
            for r in v["files"]:
                loc[r] = v["name"]
        for r in pick:
            vol = loc.get(r)
            if vol is None:
                continue
            try:
                head, arrays, tables = tsf_reader.read_shard(os.path.join(self.tmp, vol, *r.split("/")))
            except Exception as e:  # noqa: BLE001
                probs.append(f"{vol}/{r}: {type(e).__name__}: {e}")
                continue
            n += 1
            kind = head.get("kind")
            if kind not in ("g", "x", "p") or head.get("part"):
                continue
            ks = (head.get("meta") or {}).get("keys") or []
            fk = {"g": (ks[0] // BUCKET) if ks else 0, "x": ks[0] if ks else 0, "p": ks[0] if ks else 0}[kind]
            parts = {(kind, fk): {}}
            blk = [(fk, ks)]
            for src in self.by_kind.get(kind, []):
                if src.spec.kind == "npy":
                    save = dict(self.counts)
                    self._slices(src, NpyFile(self.out, src.rel), kind, blk, parts, min(ks), max(ks))
                    self.counts = save
            for name, want in parts[(kind, fk)].items():
                got = arrays.get(name)
                if got is None or got.shape != want.shape or got.tobytes() != np.ascontiguousarray(want).tobytes():
                    probs.append(f"{r}: part {name} differs from its source")
        for r in web:
            try:
                tsf_reader.read_shard(os.path.join(self.tmp, "web", *r.split("/")))
                n += 1
            except Exception as e:  # noqa: BLE001
                probs.append(f"web/{r}: {type(e).__name__}: {e}")
        self.self_checked = {"files": n, "of": len(data) + len(web), "n_problems": len(probs), "problems": probs}
        if probs:
            raise SystemExit(f"explorer: self-check failed; all {len(probs)}:\n" + "\n".join(f"  {x}" for x in probs))

    def close(self):
        self.pool.shutdown(wait=True)


TM_DATA = re.compile(r'(<script id="tm-data" type="application/json">)(.*?)(</script>)', re.S)


def _map_json(html_map, obj):
    """The map's data JSON as the map writes it (compact, R15 values already coded, line separators escaped)."""
    return html_map._js_safe(json.dumps(obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False))


def _trim():
    """glibc (Linux): the free heap returned to the system (malloc_trim). The many small tables and strings of a pass
    leave their freed memory as heap that is not reused for the next pass (measured: 112 MB of 135 MB free after the
    g pass of the fixture); trimmed after every block. Memory only; elsewhere nothing changes."""
    import sys as _sys
    if not _sys.platform.startswith("linux"):
        return
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


class NpyFile:
    """An .npy file read by slices along one axis with plain file reads: a[..., lo:hi, ...] reads the bytes of the
    slice only (one read per index of the axes before it) into a new array. No memory map: no page of the file is
    mapped into the process (a column slice through a map made the whole file resident: 2.8 GB for the xr/g arrays
    of xref/genotype at REAL_DIMS; review ED-R3), and nothing stays open to block a rename on Windows (R11). A
    Fortran-ordered file is read through a memory map that is closed before return (surfaces.array_rows)."""

    def __init__(self, out, rel):
        self.out, self.rel = out, rel
        self.path = _p(out, rel)
        with open(self.path, "rb") as fh:
            version = np.lib.format.read_magic(fh)
            hdr = np.lib.format.read_array_header_1_0 if version == (1, 0) else np.lib.format.read_array_header_2_0
            shape, self.fortran, dt = hdr(fh)
            self.offset = fh.tell()
        self.shape, self.dtype = tuple(int(x) for x in shape), np.dtype(dt)
        self.ndim = len(self.shape)
        self.nbytes = int(np.prod(self.shape, dtype=np.int64)) * self.dtype.itemsize

    def __getitem__(self, idx):
        idx = tuple(idx) if isinstance(idx, tuple) else (idx,)
        idx = idx + (slice(None),) * (self.ndim - len(idx))
        cut = [i for i, x in enumerate(idx) if x != slice(None)]
        if self.fortran or len(cut) > 1 or self.dtype.hasobject or not self.ndim or \
                any(not isinstance(idx[i], slice) for i in cut):
            return surfaces.array_rows(self.out, self.rel)[idx]
        k = cut[0] if cut else 0
        lo, hi, step = idx[k].indices(self.shape[k]) if cut else (0, self.shape[0], 1)
        if step != 1:
            return surfaces.array_rows(self.out, self.rel)[idx]
        n = max(0, hi - lo)
        inner = int(np.prod(self.shape[k + 1:], dtype=np.int64))
        outer = int(np.prod(self.shape[:k], dtype=np.int64))
        item = self.dtype.itemsize
        res = np.empty((outer, n * inner), dtype=self.dtype)
        if res.size:
            stride = self.shape[k] * inner * item
            with open(self.path, "rb") as fh:
                for o in range(outer):
                    fh.seek(self.offset + o * stride + lo * inner * item)
                    view = memoryview(res[o]).cast("B")
                    got = fh.readinto(view)
                    if got != len(view):
                        raise OSError(f"{self.rel}: short read ({got} of {len(view)} bytes)")
        return res.reshape(self.shape[:k] + (n,) + self.shape[k + 1:])


def _npy_shape(path):
    with open(path, "rb") as fh:
        version = np.lib.format.read_magic(fh)
        if version == (1, 0):
            shape, _fo, _dt = np.lib.format.read_array_header_1_0(fh)
        else:
            shape, _fo, _dt = np.lib.format.read_array_header_2_0(fh)
    return tuple(shape)


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _rmtree(path, failed=None):
    """A folder removed with common.remove_file per file (read-only files included); errors counted (and each path
    that could not be removed appended to `failed` when given)."""
    errors = 0
    for r, ds, fs in os.walk(path, topdown=False):
        for f in fs:
            try:
                common.remove_file(os.path.join(r, f))
            except OSError as e:
                errors += 1
                if failed is not None:
                    failed.append(f"{os.path.join(r, f)}: {type(e).__name__}")
        for d in ds:
            try:
                os.rmdir(os.path.join(r, d))
            except OSError:
                errors += 1
    try:
        os.rmdir(path)
    except OSError:
        if os.path.exists(path):
            errors += 1
    return errors


def swap_in(tmp, final) -> dict:
    """R14: final -> final.old, tmp -> final, final.old removed; when the first rename raises OSError (a program
    holds a handle inside the folder) each file of tmp is moved over its target with common.replace_file and the
    files of the old folder absent from the new one are removed with common.remove_file (FEASIBILITY-14). Failures
    are listed per path: errors ('explorer/<path>: <error>' of every file not moved in) and stale_not_removed (every
    old file left in place)."""
    old = final + ".old"
    res = {"how": "swap", "errors": [], "stale_not_removed": []}
    if os.path.lexists(old):
        _rmtree(old, res["stale_not_removed"])
    if not os.path.lexists(final):
        os.rename(tmp, final)
        return res
    try:
        os.rename(final, old)
    except OSError:
        res["how"] = "in place"
        new = _walk_rel(tmp)
        for rel in new:
            try:
                dst = os.path.join(final, *rel.split("/"))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                common.replace_file(os.path.join(tmp, *rel.split("/")), dst)
            except OSError as e:
                res["errors"].append(f"{ROOT}/{rel}: {type(e).__name__}")
        for rel in sorted(set(_walk_rel(final)) - set(new)):
            try:
                common.remove_file(os.path.join(final, *rel.split("/")))
            except OSError as e:
                res["stale_not_removed"].append(f"{ROOT}/{rel}: {type(e).__name__}")
        _rmtree(tmp)
        if res["errors"]:
            mark_incomplete(final, res["errors"])
        return res
    try:
        os.rename(tmp, final)
    except OSError:
        os.rename(old, final)
        raise
    _rmtree(old, res["stale_not_removed"])
    return res


def mark_incomplete(final, errors):
    """After an in-place update with failures: manifest.json of the explorer folder says complete false and lists the
    failed paths (export --explorer refuses an incomplete explorer; LOOKUPS-EXPLORER-232). A manifest that cannot be
    written stops the stage (the folder may hold files of two runs)."""
    mp = os.path.join(final, "manifest.json")
    try:
        man = surfaces.read_json_strict(mp) if os.path.isfile(mp) else {}
        man["complete"] = False
        man["swap_fallback_errors"] = list(errors)
        common.write_json(man, mp)
    except (OSError, ValueError) as e:
        raise SystemExit(f"explorer: the in-place update left {len(errors)} file(s) of the earlier explorer and "
                         f"manifest.json could not be marked incomplete ({type(e).__name__}: {e}); remove "
                         f"{final} and run the stage again. Files not updated:\n"
                         + "\n".join(f"  {x}" for x in errors)) from e


WEB_README = """# Tahoe-100M explorer: web volume

The pages (index.html, app.js, app.css), the meta files d/ (core, flags, files, docs, keys, embed, fdr, paths,
volumes, hosts), the search shards d/search/, the gene map copy map/ and validation/report.md (a copy of the run's
validation report). The data files are in the data volumes named in d/volumes.js
(data_<k>, and data_dd_<k> with --with-line-dd), each published as its own repository; d/hosts.js gives the base URL
of each. Every file is listed in MANIFEST.tsv with its bytes and sha256. tahoemap/tsf_reader.py reads any TSF1 file
of the explorer in Python; docs/explorer-data.md describes the format and every part.
"""

DATA_README = """# Tahoe-100M explorer: data volume {name}

{n} TSF1 files of the explorer (kinds: {kinds}), addressed by keys as d/paths.js of the web volume states. The
volumes are cut in path order; d/volumes.js of the web volume lists the first and last path of each. Every file is
listed in MANIFEST.tsv with its bytes and sha256. tahoemap/tsf_reader.py reads them in Python.
"""

MISSING_APP_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Tahoe-100M explorer: page files missing</title></head>
<body style="font-family:sans-serif;max-width:46em;margin:2em auto;line-height:1.5">
<h1>The explorer's page files are missing</h1>
<p>This folder holds every data file of the explorer, but not the page itself. The page files (index.html, app.js,
app.css) come from the folder tahoemap/explorer_app of the code. That folder was not in the code that ran this
stage.</p>
<p>The data are complete: MANIFEST.tsv lists every file; tahoemap/tsf_reader.py reads any of them in Python.</p>
</body></html>
"""


# ----------------------------------------------------------------------------- stage interface (contract 2.4)
def run_stage(out: str, opts) -> dict:
    """Builds OUT/explorer.tmp/ and swaps it in; returns the stage info. Memory only (no value changes): during the
    stage Arrow decodes on one thread into the system allocator and glibc returns freed arrays of at least 1 MB to the
    system (xref.fixed_mmap_threshold), so the memory of one pass is not kept for the next (6.7)."""
    import pyarrow as pa
    from .xref import fixed_mmap_threshold
    fixed_mmap_threshold()
    pool, cpus = pa.default_memory_pool(), pa.cpu_count()
    pa.set_memory_pool(pa.system_memory_pool())
    pa.set_cpu_count(1)
    try:
        return _run(out, opts)
    finally:
        pa.set_memory_pool(pool)
        pa.set_cpu_count(cpus)


def _run(out, opts):
    b = Builder(out, opts)
    try:
        b.step_a()
        b.step_b()
        b.step_c()
        b.step_d()
        b.step_f()
        b.step_e()
        b.write_flags()
        b.check_counts()
        b.write_files()
        b.drain()
        b.size_guard()
        b.cut_volumes()
        b.self_check()
        man, vrecs = b.finish()
    finally:
        b.close()
    if surfaces.OPEN_MAPS:
        raise RuntimeError(f"explorer: {surfaces.OPEN_MAPS} memory maps open at the end of the stage")
    swap = swap_in(b.tmp, _p(out, ROOT))
    n_files = sum(len(v) for v in man["volumes"].values())
    short = sum(1 for r in b.complete.values() for want, got in r["views"].values() if want != got)
    # the stamp's info holds values the stamp FileSpec declares (info.* and info.*.*: statistics); the bytes of the
    # files are in manifest.json (run facts)
    return {"run": b.run, "assets_sha": assets_sha(), "volume_names": sorted(man["volumes"]),
            "files": n_files, "sources": len(b.files), "parts": len(b.sources), "listed": [r for r, _s, _r in b.listed],
            "inputs_absent": sorted(b.absent), "nan_counts": b.nan_counts, "n_moves": len(b.moves),
            "pages_max_mb": b.pages_max_mb, "site_url": b.site, "line_dd": b.line_dd, "n_warnings": len(b.warnings),
            "self_check_files": b.self_checked["files"], "self_check_of": b.self_checked["of"],
            "self_check_problems": b.self_checked["n_problems"], "rows_sources": len(b.complete),
            "rows_short": short, "swap": swap["how"], "swap_fallback_errors": swap["errors"],
            "stale_not_removed": swap["stale_not_removed"],
            "parameters": schema.parameters_record("explorer")}


# ----------------------------------------------------------------------------- need (70-surfaces 6.7)
# Disk: the text bytes of a part per raw byte of its source. Arrays: measured on the run's own array when OUT holds it
# (array_ratio: zlib level ZLIB_LEVEL and base64 of the byte-planar slices at SAMPLE_KEYS keys), else ARRAY_RATIO.
# Tables: per kind, text bytes per byte of the source file (parquet or csv), measured on the seed-0 fixture (G 1,222)
# and the G 5,000 fixture (review ED-R4; the two values and their mean in docs/explorer-data.md); bound: the rows in
# memory (rows x mem_row_bytes) x BOUND.
ARRAY_RATIO = 0.95
BOUND = 1.40
SAMPLE_KEYS = 6
TABLE_RATIO = {"g": 0.88, "cs": 0.88, "p": 1.0, "l": 0.86, "pl": 0.56, "xg": 0.9, "xm": 0.49, "xv": 0.36, "xl": 0.30,
               "xu": 0.9, "t": 0.5, "dr": 1.5, "xd": 1.3, "m": 1.0, "xs": 0.5}
WEB_FIXED_B = 1_000_000       # the web volume: pages, d/ meta files other than keys and search (measured 1.0-1.1 MB)
WEB_PER_TOKEN = 80            # ... + keys.js and search shard rows per token
MAP_PER_TOKEN = 4_500         # the map copy per token when OUT has no map yet (4.5 MB at G 1,222; 21.7 MB at 5,000)
SEARCH_PER_TOKEN = 8          # xr/search.js per token (the fixtures' annotations; the bound allows 1.6 KB per token)
# Memory (GB; TAHOEMAP_TEST_CHUNKS=min, the smallest blocks), measured on the two fixtures (review ED-R3):
BASE_GB = 0.20             # libraries, schema, flag registry, routes, the writer pool (0.13-0.14 GB after step A)
KEPT_GB = 0.075            # memory the allocator keeps after the passes: 0.09 GB at G 1,222, 0.14 GB at G 5,000 ...
KEPT_PER_TOKEN = 13_000    # ... + 13 KB per token (counted at every width: not shown to stay flat beyond 5,000)
PART_FACTOR = 10           # a part written from rows read lazily: peak over the pass's start per raw byte (9.4)
MAP_FACTOR = 9             # the map data parsed to set explorer_base: per byte of the JSON (8.9)
BLOCK_FACTOR = 3           # a block of keys: its slices and rows, the files' parts, their encoding


def array_ratio(out, rel, route):
    """Text bytes per raw byte of an array's parts: SAMPLE_KEYS slices along the route's axis (whole files: blocks of
    rows), cast to the stored dtype, byte-planar, compressed and base64-encoded as the files are; None when the array
    cannot be read."""
    try:
        a = NpyFile(out, rel)
    except (OSError, ValueError):
        return None
    if not a.ndim or not a.nbytes:
        return None
    ax = route.axis if route.form == "slice" and route.axis >= 0 else 0
    n = a.shape[ax]
    per = max(1, a.nbytes // max(1, n))
    width = 1 if route.form == "slice" else max(1, min(n // SAMPLE_KEYS, (1 << 20) // per))
    co = zlib.compressobj(ZLIB_LEVEL)
    raw = comp = 0
    for i in np.unique(np.linspace(0, max(0, n - width), SAMPLE_KEYS).round().astype(np.int64)):
        idx = [slice(None)] * a.ndim
        idx[ax] = slice(int(i), int(i) + width)
        v = np.ascontiguousarray(a[tuple(idx)])
        if route.dtype:
            with np.errstate(over="ignore", invalid="ignore"):
                v = v.astype(route.dtype)
        b = v.reshape(-1).view(np.uint8).reshape(-1, v.dtype.itemsize).T.tobytes() if v.dtype.itemsize > 1 \
            else v.tobytes()
        raw += len(b)
        comp += len(co.compress(b))     # one stream, as a file holds many slices
    comp += len(co.flush())
    return 4 * -(-comp // 3) / raw if raw else None


def _scale_of(spec, dims, run_dims):
    """Rows at dims per row of the run: the product of dims / run dims of the entities of the table's key columns
    (gene: G, dd: D, line: L, well: N; each entity once)."""
    f = 1.0
    if run_dims is None:
        return f
    ents = {c.entity for c in spec.columns if c.role in ("key", "key_ref") and c.entity}
    for e, d in (("gene", "G"), ("dd", "D"), ("line", "L"), ("well", "N")):
        if e in ents:
            f *= getattr(dims, d) / max(1, getattr(run_dims, d))
    return f


def source_bytes(dims, out=None):
    """{kind: [estimate, bound, raw]} of the routed sources at dims: arrays from their FileSpec axes at dims (one file
    of a pattern x the run's files of it) x array_ratio (sampled from OUT's array, else ARRAY_RATIO); tables from the
    run's file bytes x TABLE_RATIO of the kind, scaled to dims by the entities of their key columns (_scale_of); the
    bound from the raw bytes (arrays at the stored dtype, tables rows x mem_row_bytes) x BOUND."""
    import glob as _glob
    sch = schema.load()
    res = {}
    run_dims = None
    if out and os.path.exists(_p(out, "atlas/effects/info.json")):
        try:
            run_dims = common.dims_of(out)
        except Exception:  # noqa: BLE001
            run_dims = None
    for r in ED.route_list():
        if r.form == "listed" or r.kind in ("y",):
            continue
        pat = "*" in r.src or "{" in r.src
        s = next((x for x in sch.specs if x.path == r.src), None)
        if s is None:
            continue
        if out and pat:
            files = sorted(_glob.glob(_p(out, re.sub(r"\{[^}]*\}", "*", s.path))))
        else:
            files = [_p(out, s.path)] if out and os.path.exists(_p(out, s.path)) else []
        if pat and not files:
            continue
        if not files and (run_dims is not None and _stamped(out, s.stage) or s.when or not s.required):
            continue        # not written by this run (an option's file), or optional: no part
        acc = res.setdefault(r.kind, [0.0, 0.0, 0.0])
        if s.kind == "npy":
            shp = _npy_shape(files[0]) if files else None
            one = ED.file_real_bytes(s, sch.axes, dims, shp) or 0
            n_files = len(files) if pat else 1
            if pat and run_dims is not None and "build_row" in s.axes:
                n_files = int(dims.P)           # one plate group per plate
            b = one * n_files
            if r.dtype:
                b = b * np.dtype(r.dtype).itemsize // 4
            rel = os.path.relpath(files[0], out).replace(os.sep, "/") if files else None
            ratio = array_ratio(out, rel, r) if rel else None
            acc[0] += b * (ratio if ratio is not None else ARRAY_RATIO)
            acc[1] += b * BOUND
            acc[2] += b
        else:
            if not files or run_dims is None:
                continue
            import pyarrow.parquet as pq
            f = _scale_of(s, dims, run_dims)
            for fp in files:
                sz = os.path.getsize(fp)
                if fp.endswith(".parquet"):
                    with pq.ParquetFile(fp) as pf:
                        mem = pf.metadata.num_rows * mem_row_bytes(s)
                else:
                    mem = sz * 3
                acc[0] += sz * f * TABLE_RATIO.get(r.kind, 0.9)
                acc[1] += max(mem, sz) * f * BOUND
                acc[2] += mem * f
    return res


def _file_count(kind, dims, out, n_sources):
    G, D = int(dims.G), int(dims.D)
    return {"g": -(-G // BUCKET) + 1, "xg": -(-G // BUCKET) + 1, "x": G, "p": D + 1, "l": int(dims.L) + 1,
            "dr": int(dims.DR), "xd": int(dims.DR), "pl": int(dims.P), "xl": 1, "xm": 1, "m": 64,
            "cs": 4, "xu": 4}.get(kind, n_sources)


def unit_bytes_at(dims, kind, out=None):
    """Bytes one entity key brings into a block of a pass at dims: its slice of every array routed to the kind (from
    the FileSpec axes) and its rows of every table (the run's rows per key x mem_row_bytes, scaled by _scale_of)."""
    sch = schema.load()
    run_dims = None
    if out and os.path.exists(_p(out, "atlas/effects/info.json")):
        try:
            run_dims = common.dims_of(out)
        except Exception:  # noqa: BLE001
            run_dims = None
    n_keys = {"gene": int(dims.G), "dd": int(dims.D)}
    tot = 0
    for r in ED.route_list():
        if r.kind != kind or r.form not in ("rows", "slice"):
            continue
        s = next((x for x in sch.specs if x.path == r.src), None)
        if s is None:
            continue
        if s.kind == "npy":
            b = ED.file_real_bytes(s, sch.axes, dims) or 0
            tot += b // max(1, n_keys.get(r.entity, int(dims.G)))
        elif out and run_dims is not None and os.path.exists(_p(out, s.path)) and s.path.endswith(".parquet"):
            import pyarrow.parquet as pq
            with pq.ParquetFile(_p(out, s.path)) as pf:
                rows = pf.metadata.num_rows
            run_keys = {"gene": int(run_dims.G), "dd": int(run_dims.D)}.get(r.entity, int(run_dims.G))
            tot += int(rows * _scale_of(s, dims, run_dims) * mem_row_bytes(s) / max(1, n_keys.get(r.entity,
                                                                                               run_keys)))
    return int(tot)


def need(dims, opts) -> common.Need:
    """Memory and disk plan (70-surfaces 6.7), measured on the seed-0 fixture (G 1,222) and the G 5,000 fixture with
    TAHOEMAP_TEST_CHUNKS=min (review ED-R3, -R4). Memory: the base (libraries, key tables, what the allocator keeps
    after the passes) and the largest pass: a block of step B (LINE_CHUNK tokens, or the block of a pass with tables
    read by row filter: at most FILTER_BLOCK_GB) x BLOCK_FACTOR, step C's block of DD_CHUNK drug-doses, one part
    written from rows read lazily (a cs file of the random sets, a build group array: STREAM_PART_BYTES x
    PART_FACTOR), the map data parsed for the copy, the cross-reference terms; with --with-line-dd step F. Disk:
    source_bytes per kind, the web volume, the manifests."""
    G, D, L = int(dims.G), int(dims.D), int(dims.L)
    out = getattr(opts, "out", None)
    if out and not os.path.isdir(_p(out, "atlas")):
        out = None
    mem_gb = float(getattr(opts, "memory_gb", None) or common.memory_gb_default())
    holds = {
        "libraries (numpy, pandas, pyarrow), schema, flag registry, routes, the writer pool": BASE_GB,
        "key tables and maps (G x 300 B)": G * 300 / 1e9,
        f"memory the allocator keeps after the passes ({KEPT_GB} GB + {KEPT_PER_TOKEN:,} B per token)":
            KEPT_GB + G * KEPT_PER_TOKEN / 1e9}
    passes = {}
    for kind in ("g", "x", "xg"):
        unit = unit_bytes_at(dims, kind, out)
        blk = min(G, LINE_CHUNK)
        b = blk * unit
        if kind in ("g", "xg"):     # passes with tables read by row filter: blocks of >= G / MAX_FILTER_SCANS tokens
            b = max(b, min(-(-G // MAX_FILTER_SCANS) * unit, FILTER_BLOCK_GB * 1e9))
        passes[f"step B, pass {kind}: a block of tokens ({unit:,} B per token) x {BLOCK_FACTOR}"] = \
            b * BLOCK_FACTOR / 1e9
    passes[f"step C: {DD_CHUNK} drug-doses of every dd-first array and table x {BLOCK_FACTOR}"] = \
        DD_CHUNK * unit_bytes_at(dims, "p", out) * BLOCK_FACTOR / 1e9
    passes[f"one part written from rows read lazily ({STREAM_PART_BYTES // 2 ** 20} MiB x {PART_FACTOR})"] = \
        STREAM_PART_BYTES * PART_FACTOR / 1e9
    page = os.path.getsize(_p(out, "map/gene_map.html")) if out and os.path.isfile(_p(out, "map/gene_map.html")) \
        else 20 * 2 ** 20
    passes[f"the map data parsed for the copy (at most 20 MiB x {MAP_FACTOR})"] = \
        min(page, 20 * 2 ** 20) * MAP_FACTOR / 1e9
    passes["the cross-reference search terms (G x 20 x 200 B)"] = G * 20 * 200 / 1e9
    ny = len(ED.LINE_DD)
    if getattr(opts, "line_dd", False):
        ddb = common.chunk_size(mem_gb, G * L * Y_BYTES * ny, D, fixed_gb=0.4, share=0.5)
        passes[f"step F: {ddb} drug-doses x G x L x {Y_BYTES} B x {ny} arrays"] = ddb * G * L * Y_BYTES * ny / 1e9
    top = max(passes, key=passes.get)
    holds[f"the largest pass: {top}"] = passes[top]
    src = source_bytes(dims, out)
    if out is None:         # a run not made yet (preflight of a whole run): the tables and pattern files by entity
        for kind, f in FRESH_BYTES.items():
            b = f(dims)
            acc = src.setdefault(kind, [0.0, 0.0, 0.0])
            acc[0] += b
            acc[1] += b * 4
    disk, bound = {}, {}
    for kind, (est, bnd, _raw) in sorted(src.items()):
        key = kind_glob(kind)
        head = _file_count(kind, dims, out, 1) * HEAD_BYTES
        disk[key] = disk.get(key, 0) + int(est + head)
        bound[key] = bound.get(key, 0) + int(bnd + 4 * head) + 1_000_000
    web = G * WEB_PER_TOKEN + WEB_FIXED_B
    if out and os.path.isfile(_p(out, "map/gene_map.html")):
        web += sum(os.path.getsize(os.path.join(r, f)) for r, _d, fs in os.walk(_p(out, "map")) for f in fs)
    else:
        web += G * MAP_PER_TOKEN
    if out and os.path.isfile(_p(out, "validation/report.md")):
        web += os.path.getsize(_p(out, "validation/report.md"))
    n_files = G + D + 400 + sum(1 for r in ED.route_list() if r.kind in ("t", "xv", "xs"))
    for key, b, bd in ((f"{ROOT}/web/**", web, web * 4 + 2_000_000),
                       (f"{ROOT}/manifest.json", n_files * 140, n_files * 400 + 2_000_000),
                       (f"{ROOT}/data_*/README.md", 1_000, 2_000_000),
                       (f"{ROOT}/data_*/MANIFEST.tsv", n_files * 95, n_files * 400 + 2_000_000),
                       (f"{ROOT}/data_*/d/**", 0, web + 2_000_000),
                       (f"{ROOT}/data_*/xr/search.js", G * SEARCH_PER_TOKEN, G * 1_600 + 2_000_000)):
        disk[key] = int(b)
        bound[key] = int(bd)
    if getattr(opts, "line_dd", False):
        k = f"{ROOT}/data_dd_*/y/**"
        disk[k] = int(D * G * L * 2 * ny * 1.07)
        bound[k] = int(D * G * L * 2 * ny * 1.4) + 1_000_000
    tmp = {f"tmp:{ROOT}.old": _folder_bytes(_p(out, ROOT)) if out else 0}
    notes = ["data volumes of at most DATA_VOLUME_MAX_MB MiB; bytes from the routed sources",
             "passes (GB): " + "; ".join(f"{k}: {v:.3f}" for k, v in passes.items())]
    return common.Need(stage="explorer", mem_holds=holds, disk_bytes=disk, tmp_bytes=tmp, disk_bound=bound,
                       notes=notes)


HEAD_BYTES = 1_500           # header and meta of one data file after zlib and base64 (parts list, keys)
# without OUT (a run not made yet): the files whose sizes come from the run's rows, per kind, from the two fixtures:
# g tables 121-129 B per (token, drug-dose); cs 9.2-10.9 KB per token (random sets of G rows); the build's group
# arrays (t/) 0.24-0.36 of NP x G x 4 B
FRESH_BYTES = {"g": lambda d: int(d.G) * int(d.D) * 130, "cs": lambda d: int(d.G) * 11_000,
               "t": lambda d: int(int(d.NP) * int(d.G) * 4 * 0.36)}


def kind_glob(kind):
    """The OUT-relative glob of the files of a kind (need() disk keys, test_scale coverage)."""
    pat = P["kinds"][kind][0] if kind in P["kinds"] else kind
    head = pat.split("{")[0].rstrip("/")
    vol = "data_dd_*" if kind == "y" else "data_*"
    if "{" not in pat:
        return f"{ROOT}/{vol}/{pat}"
    return f"{ROOT}/{vol}/{head}/**"


def _folder_bytes(path):
    tot = 0
    for r, _d, fs in os.walk(path):
        for f in fs:
            try:
                tot += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return tot


def refresh_assets(out):
    """Copy the app files again into OUT/explorer/web (when only tahoemap/explorer_app changed): the web
    MANIFEST.tsv, manifest.json and the stamp's assets_sha are updated; the data files are not touched."""
    web = _p(out, f"{ROOT}/web")
    if not os.path.isdir(web):
        raise SystemExit(f"explorer: {web} does not exist; run the explorer stage first")

    class _W:
        def __init__(self):
            self.tmp = _p(out, ROOT)
            self.written = {}

        put_text = Builder.put_text
    w = _W()
    for rel in ("app.js", "app.css", "index.html"):
        p = os.path.join(web, rel)
        if os.path.exists(p):
            common.remove_file(p)
    note = Builder.write_app(w)
    b = Builder.__new__(Builder)
    recs, _sha_w = Builder._manifest(b, web)
    mp = _p(out, f"{ROOT}/manifest.json")
    if os.path.exists(mp):
        man = surfaces.read_json_strict(mp)
        man.setdefault("volumes", {})["web"] = recs
        man["assets_sha"] = assets_sha()
        common.write_json(man, mp)
    st = common.read_stamp(out, "explorer")
    if st is not None:
        info = st.get("info") or {}
        info.update(assets_sha=assets_sha(), app=note)
        common.stamp_stage(out, "explorer", st.get("version", VERSION), info, options=st.get("options"),
                           vehicle=st.get("vehicle"))
    common.log(f"Explorer: app files refreshed in {web} ({note})")
    return note
