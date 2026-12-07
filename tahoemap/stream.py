"""stream - the build stage (contract 2.0.0; 10-core section 2): every cell's counts summed into its (sample,
cell_line_id) profile, one group of profiles per plate, from local files or streamed from Hugging Face (each
expression file fetched, summed into its plate's group and deleted; disk need: the pseudobulk, ~17 GB, plus the files
in flight).

Per group (one plate): the distinct (sample, line id) pairs of its files are fixed first (column projection), the
accumulator is allocated once, and each batch adds the list entries 1..end of every cell (entry 0 is the source's
marker token: counted, not summed). Token ids outside the gene metadata's range stop the build unless
--allow-token-overflow (then they are counted and left out). The outputs are written atomically; a group whose files
exist and whose file list is unchanged is kept (a stopped build resumes). Then the sample map: plate, drug, every
(conc, unit) pair of drugname_drugconc, the well position chosen from the barcode fields (or --layout), and
build_info.json with the counts of the build.

Windows: the build's worker processes use the spawn context and a job object that ends them with the build
(_tie_children_to_this_process); _stop_pool ends each worker with the processes it started (taskkill /T /F); with one
worker the groups are summed in the main process. Each streamed build sums its files in a folder of its own
(<OUT>/hf/in_flight/<pid>); what an earlier build left there is removed as far as it can be."""

import glob
import math
import os
import re
import shutil
import subprocess
import threading
import time
from collections import defaultdict
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
import multiprocessing as mp

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as _pq

from . import common
from . import tlib as T
from .common import log, mark_output, note_children, urlopen

CONTRACT = "2.0.0"
VERSION = 4
RESUMABLE = True                   # finished groups are kept and reused unless --redo or --reindex (C2.8)

REPO = "https://huggingface.co/datasets/tahoebio/Tahoe-100M/resolve/main/"
API = "https://huggingface.co/api/datasets/tahoebio/Tahoe-100M/tree/main/data"
META = ("gene_metadata", "sample_metadata", "cell_line_metadata", "drug_metadata")
PREFETCH = 2                       # files fetched ahead of the one being summed (per worker)
HF_FILE_BYTES = 200_000_000        # sizing constant: twice the mean size of a streamed expression file
BUILD_BATCH_ENTRIES = 5_000_000    # list entries per batch at most (sizing constant; no value depends on it)
N_FILES_STREAMED = 3388            # expression files of the streamed source
COUNT_MAX = 16_777_216             # 2**24: integer sums are exact in float32 up to this
FILE_PLATES = "file_plates.json"   # in <OUT>/hf: the plate of each streamed file (there = a streamed build)
IN_FLIGHT = "in_flight"            # in <OUT>/hf: the files being summed; never indexed as data
DELETE_TRIES = 3                   # failed deletions of a finished file before a message (Windows: still open)
OF_RE = re.compile(r"-(\d+)-of-(\d+)\.parquet$")   # Tahoe's file naming: train-00012-of-03388.parquet
BUILD_COLS = ["genes", "expressions", "BARCODE_SUB_LIB_ID", "sample", "plate", "drug", "cell_line_id"]
SAMPLE_COLS = ["sample", "drugname_drugconc", "plate", "drug", "mean_gene_count", "mean_tscp_count",
               "mean_pcnt_mito"]
GENE_COLS = ["token_id", "gene_symbol", "ensembl_id"]
NOT_COPIED_SUFFIX = "-notes-approval"   # the drug metadata column a streamed build leaves out of its copy
SHOW = 20                          # names listed in a stop message at most

# Kept for cli and tests/test_windows.py until their owners land (plan/requests/core--final.md). The module
# attributes T (tlib) and subprocess that tests/test_windows.py also reads stay importable, but are not listed here:
# test_contract.deprecated_unused matches bare names, and every `import subprocess` would count as a use.
DEPRECATED = {"build": "contract", "build_local": "contract", "fetch_metadata": "contract", "FILE_PLATES": "contract",
              "IN_FLIGHT": "harness", "_JOB": "harness", "_stop_pool": "harness",
              "_tie_children_to_this_process": "harness"}


class BuildStop(ValueError):
    """A condition of the input that stops the build; the message names the file, sample or id."""


class MarkerError(BuildStop):
    """Entry 0 of the cells' lists holds more than one distinct token id over the build."""


class TokenOverflow(BuildStop):
    """List entries with a token id outside [0, G) (without --allow-token-overflow)."""


class CountOverflow(BuildStop):
    """A summed count above 2**24 (no longer exact in float32)."""


class SampleConflict(BuildStop):
    """One sample with two (plate, drug) pairs in the expression files, or two differing metadata rows."""


class UnitConflict(BuildStop):
    """One drug with two concentration units over its wells."""


class UnreadablePlate(BuildStop):
    """An expression file whose plate column cannot be read."""


def _names(items, n_all=None):
    items = list(items)
    n = len(items) if n_all is None else n_all
    head = ", ".join(str(x) for x in items[:SHOW])
    return head + (f" ({common.k_of_n(min(SHOW, len(items)), n)})" if n > SHOW else "")


def _write_text(path, text):
    T.write_text_atomic(path, text)


def _read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return None


def fetch(url, dest, tries=6):
    """Download with curl (follows redirects, honours HTTPS_PROXY and the system CA store); verify it opens."""
    err = ""
    for k in range(tries):
        r = subprocess.run(["curl", "-sSfL", "--retry", "3", "-m", "1800", "-o", dest + ".part", url],
                           capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(dest + ".part") and os.path.getsize(dest + ".part") > 1000:
            common.replace_file(dest + ".part", dest)
            if not dest.endswith(".parquet"):
                return dest
            try:
                _pq.ParquetFile(dest).metadata
                return dest
            except Exception as e:  # noqa: BLE001
                err = str(e)
        else:
            err = r.stderr.strip()
        time.sleep(2 ** k)
    raise RuntimeError(f"download failed after {tries} tries: {url}: {err}")


def list_files():
    """(names, source): the expression files from the Hugging Face API (paged; source "api"); when the listing
    fails, the known naming of 3,388 files (source "assumed naming")."""
    names, url = [], API
    try:
        while url:
            with urlopen(url, 60) as resp:
                import json
                names += [d["path"] for d in json.load(resp) if d.get("path", "").endswith(".parquet")]
                link = resp.headers.get("Link", "")
            m = re.search(r'<([^>]+)>;\s*rel="next"', link)
            url = m.group(1) if m else None
    except Exception as e:  # noqa: BLE001
        log(f"  could not list the files ({e}); using the known naming of {N_FILES_STREAMED:,} files")
        names = []
    if not names:
        return [f"data/train-{i:05d}-of-{N_FILES_STREAMED:05d}.parquet" for i in range(N_FILES_STREAMED)], \
            "assumed naming"
    return sorted(set(names)), "api"


class RangeFile:
    """A read-only, seekable file over HTTP range requests (enough for pyarrow to read a parquet footer)."""

    def __init__(self, url, tail=1 << 16):
        self.url, self.pos, self.closed = url, 0, False
        data, total = self._get(f"bytes=-{tail}")
        self.size = total
        self.cache_start, self.cache = total - len(data), data

    def _get(self, rng):
        import urllib.request
        req = urllib.request.Request(self.url, headers={"Range": rng})
        with urlopen(req, 120) as r:
            data = r.read()
            cr = r.headers.get("Content-Range", "")
        total = int(cr.rsplit("/", 1)[1]) if "/" in cr else len(data)
        return data, total

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        n = max(0, min(n, self.size - self.pos))
        if not n:
            return b""
        a, b = self.pos, self.pos + n
        if a >= self.cache_start:
            out = self.cache[a - self.cache_start:b - self.cache_start]
        else:
            out, _ = self._get(f"bytes={a}-{b - 1}")
        self.pos += len(out)
        return out

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else (self.pos + off if whence == 1 else self.size + off)
        return self.pos

    def tell(self):
        return self.pos

    def readable(self):
        return True

    def seekable(self):
        return True

    def close(self):
        self.closed = True


def _plate_from_file(pf):
    """The plate of a file: the smallest plate value (code-point order) of its row-group statistics; the column's
    values when a row group has no statistics."""
    md = pf.metadata
    names = md.schema.to_arrow_schema().names
    if "plate" not in names:
        raise KeyError("no plate column")
    ci = next(i for i in range(md.num_columns) if md.schema.column(i).path == "plate")
    vals = set()
    for g in range(md.num_row_groups):
        s = md.row_group(g).column(ci).statistics
        if s is None or not s.has_min_max:
            col = pf.read_row_group(g, columns=["plate"]).column(0)
            vals.update(str(v) for v in pc.unique(pc.cast(col, pa.string())).to_pylist() if v is not None)
            continue
        for v in (s.min, s.max):
            vals.add(v.decode() if isinstance(v, bytes) else str(v))
    if not vals:
        raise ValueError("no plate value")
    return sorted(vals)[0]


def file_plate(path):
    """(path, plate) of a local expression file; UnreadablePlate naming the file and the exception."""
    try:
        return path, _plate_from_file(_pq.ParquetFile(path))
    except Exception as e:  # noqa: BLE001 - every failure stops the build, named
        raise UnreadablePlate(f"build: the plate column of {common.printable(path)} cannot be read "
                              f"({type(e).__name__}: {e})") from None


def plate_of(rel):
    """(rel, plate) of a streamed file from its footer (HTTP range requests; tried 5 times)."""
    err = None
    for k in range(5):
        try:
            return rel, _plate_from_file(_pq.ParquetFile(RangeFile(REPO + rel)))
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(2 ** k)
    raise UnreadablePlate(f"build: the plate of {rel} could not be read ({type(err).__name__}: {err})")


# ----------------------------------------------------------------------------- worker side
_W = {}


def _init_worker(next_of, tmp):
    """A streaming worker: files named by URL are fetched (and the next PREFETCH ones of its plate in the
    background) when the group opens them, and deleted once read."""
    _W.update(next_of=next_of, tmp=tmp, pool=ThreadPoolExecutor(PREFETCH), futs={}, prev=None, to_delete=[],
              lock=threading.Lock())


def _open(f):
    if str(f).startswith("http") and _W:
        return _open_streamed(f)
    return _pq.ParquetFile(f)


def _open_keys(f):
    if str(f).startswith("http"):
        return _pq.ParquetFile(RangeFile(f))
    return _pq.ParquetFile(f)


def _local(url):
    return os.path.join(_W["tmp"], re.sub(r"[^\w.-]+", "_", url.rsplit("/", 1)[-1]))


def _want(url):
    if url and url not in _W["futs"]:
        _W["futs"][url] = _W["pool"].submit(fetch, url, _local(url))


def _open_streamed(url, *a, **kw):
    if not str(url).startswith("http"):
        return _pq.ParquetFile(url, *a, **kw)
    _want(url)
    nxt = url
    for _ in range(PREFETCH):
        nxt = _W["next_of"].get(nxt)
        _want(nxt)
    path = _W["futs"].pop(url).result()
    pf = _pq.ParquetFile(path, *a, **kw)
    prev, _W["prev"] = _W["prev"], path
    if prev:
        _W["to_delete"].append([prev, 0])
    _sweep()
    return pf


def _sweep():
    """Delete the files already read. On Windows the file read just before is often still open (the caller still holds
    its ParquetFile): it is kept on the list and deleted at a later call, once released."""
    keep = []
    for item in _W["to_delete"]:
        try:
            if os.path.exists(item[0]):
                common.remove_file(item[0])
        except OSError as e:
            item[1] += 1
            if item[1] == DELETE_TRIES:
                log(f"  could not delete {item[0]} yet ({e}); trying again with the next files")
            keep.append(item)
    _W["to_delete"] = keep


# ----------------------------------------------------------------------------- driver
def fetch_metadata(meta_dir):
    os.makedirs(meta_dir, exist_ok=True)
    for t in META:
        p = os.path.join(meta_dir, t + ".parquet")
        if not os.path.exists(p) or os.path.getsize(p) < 1000:
            log(f"  fetching metadata/{t}.parquet")
            fetch(f"{REPO}metadata/{t}.parquet", p)


def clear_in_flight(root):
    """Remove what earlier builds left in <out>/hf/in_flight (their own subfolders, or loose files of older
    versions). A file still in use - on Windows, a process of an earlier build that is still running - stays; it is
    named, never an error. Returns the number of entries left."""
    left = []
    for e in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        p = os.path.join(root, e)
        if e == ".not_tahoe_input":
            continue
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p, ignore_errors=True)
            if os.path.exists(p):
                left.append(p)
        else:
            try:
                common.remove_file(p)
            except OSError:
                left.append(p)
    if left:
        log(f"  {len(left)} file(s) or folder(s) of an earlier build in {root} are still in use and stay there (is a "
            "process of that build still running?): " + ", ".join(os.path.basename(x) for x in left[:5]))
    return len(left)


# ----------------------------------------------------------------------------- one group (one plate)
def _col(batch, name):
    return batch.column(batch.schema.get_field_index(name))


def _texts(arr):
    """A pyarrow string-like column as an object array (None for null)."""
    return np.array(pc.cast(arr, pa.string()).to_pylist(), dtype=object)


def _line_keys(lines):
    """(normalized line ids, n null, n text): missing ids (tlib.LINE_ID_MISSING_TEXTS) become ''."""
    miss, null = T.missing_line_ids(lines)
    out = np.where(miss, "", np.array(["" if x is None else str(x) for x in lines], dtype=object))
    return out.astype(object), int(null.sum()), int((miss & ~null).sum())


def _pair_text(samples, lines):
    """'<sample>\t<line id>' per cell (object array): the key of a profile row."""
    s = pd.Series(samples, dtype=object).fillna("").astype(str)
    return s.str.cat(pd.Series(lines, dtype=object).astype(str), sep="\t").to_numpy(dtype=object)


def _genes_leaf(md):
    for i in range(md.num_columns):
        if md.schema.column(i).path.split(".")[0] == "genes":
            return i
    return None


def _group_paths(pb, gid):
    base = os.path.join(pb, f"group{gid:03d}")
    return {"npy": base + ".npy", "profiles": base + "_profiles.csv", "barcodes": base + "_barcodes.csv",
            "samples": base + "_samples.csv", "files": base + "_files.txt", "build": base + "_build.json"}


def _rel_of(pb, path):
    out = os.path.dirname(os.path.dirname(pb))
    return out, os.path.relpath(path, out).replace(os.sep, "/")


def _build_group(job):
    """Sum every cell of one plate's files into its (sample, line id) profile row. job = (gid, plate, files, G, pb,
    batch_size, allow_token_overflow). Returns the group's record (counts of _build.json, line ids, reused)."""
    gid, name, files, G, pb, batch_size = job[:6]
    allow_overflow = bool(job[6]) if len(job) > 6 else False
    P = _group_paths(pb, gid)
    want = "\n".join(files)
    if all(os.path.exists(P[k]) for k in P) and _read_text(P["files"]) == want:
        rec = common.read_json(P["build"])
        if isinstance(rec, dict) and "n_cells" in rec:
            return dict(rec, gid=gid, plate=name, reused=True)
    try:
        pa.set_cpu_count(1)
    except Exception:  # noqa: BLE001
        pass
    # a. key pre-pass: the distinct (sample, line id) pairs in first-seen order
    keys = {}
    for f in files:
        pf = _open_keys(f)
        for b in pf.iter_batches(batch_size=max(1, int(batch_size)) * 8, columns=["sample", "cell_line_id"],
                                 use_threads=False):
            s = _texts(_col(b, "sample"))
            ln, _, _ = _line_keys(_texts(_col(b, "cell_line_id")))
            for k in pd.unique(_pair_text(s, ln)):
                if k not in keys:
                    keys[k] = len(keys)
        del pf
    n_rows = len(keys)
    acc = np.zeros((n_rows, G), dtype=np.float32)
    ncell = np.zeros(n_rows, dtype=np.int64)
    ngen = np.zeros(n_rows, dtype=np.int64)
    bc = defaultdict(int)
    pairs = defaultdict(set)
    e0 = defaultdict(int)
    e0_min, e0_max = math.inf, -math.inf
    n_out, v_out, n_entries, n_null, n_text, cells = 0, 0.0, 0, 0, 0, 0
    out_ids, out_file = set(), None
    t0 = time.time()
    for k_file, f in enumerate(files, 1):
        pf = _open(f)
        md = pf.metadata
        leaf = _genes_leaf(md)
        for rg in range(md.num_row_groups):
            rg_rows = md.row_group(rg).num_rows
            rg_ent = md.row_group(rg).column(leaf).num_values if leaf is not None else rg_rows
            rows = max(1, min(int(batch_size), int(BUILD_BATCH_ENTRIES * rg_rows // max(1, rg_ent))))
            for b in pf.iter_batches(batch_size=rows, row_groups=[rg], columns=BUILD_COLS, use_threads=False):
                n = b.num_rows
                if not n:
                    continue
                samples = _texts(_col(b, "sample"))
                ln, a_null, a_text = _line_keys(_texts(_col(b, "cell_line_id")))
                n_null += a_null
                n_text += a_text
                prow = pd.Series(_pair_text(samples, ln)).map(keys).to_numpy(dtype=np.int64)
                genes, expr = _col(b, "genes"), _col(b, "expressions")
                lens = pc.fill_null(pc.list_value_length(genes), 0).to_numpy(zero_copy_only=False).astype(np.int64)
                vals = np.asarray(pc.list_flatten(genes).to_numpy(zero_copy_only=False)).astype(np.int64, copy=False)
                ex = np.asarray(pc.list_flatten(expr).to_numpy(zero_copy_only=False), dtype=np.float32)
                offs = np.zeros(n + 1, dtype=np.int64)
                np.cumsum(lens, out=offs[1:])
                has = lens > 0
                first = offs[:-1][has]
                if first.size:
                    t0_, v0_ = vals[first], ex[first]
                    u, c = np.unique(t0_, return_counts=True)
                    for t_, c_ in zip(u.tolist(), c.tolist()):
                        e0[int(t_)] += int(c_)
                    e0_min, e0_max = min(e0_min, float(v0_.min())), max(e0_max, float(v0_.max()))
                body = np.ones(vals.size, dtype=bool)
                body[first] = False
                br = np.repeat(prow, lens)[body]
                bt, bv = vals[body], ex[body]
                n_entries += int(bt.size)
                out = (bt < 0) | (bt >= G)
                if out.any():
                    n_out += int(out.sum())
                    v_out += float(bv[out].sum(dtype=np.float64))
                    if len(out_ids) < SHOW:
                        out_ids.update(int(x) for x in np.unique(bt[out])[:SHOW].tolist())
                    out_file = out_file or f
                    keep = ~out
                    br, bt, bv = br[keep], bt[keep], bv[keep]
                np.add.at(acc.reshape(-1), br * G + bt, bv)
                np.add.at(ncell, prow, 1)
                np.add.at(ngen, prow, np.maximum(lens - 1, 0))
                bcode = pd.Series(_texts(_col(b, "BARCODE_SUB_LIB_ID")), dtype=object).fillna("").astype(str)
                fields = bcode.str.split("-", n=1).str[0].str.split("_", expand=True)
                for k in range(min(3, fields.shape[1])):
                    v = pd.to_numeric(fields[k], errors="coerce")
                    t = pd.DataFrame({"sample": samples, "value": v.to_numpy()}).dropna()
                    for (s_, v_), c_ in t.groupby(["sample", "value"]).size().items():
                        bc[(s_, k, float(v_))] += int(c_)
                pl = _texts(_col(b, "plate"))
                dr = _texts(_col(b, "drug"))
                trip = pd.DataFrame({"s": samples, "p": pl, "d": dr}).drop_duplicates()
                for s_, p_, d_ in trip.itertuples(index=False):
                    pairs[s_].add(("" if p_ is None else str(p_), "" if d_ is None else str(d_)))
                cells += n
        del pf
        if k_file % 25 == 0:
            el = time.time() - t0
            log(f"    {name}: {k_file}/{len(files)} files, {cells:,} cells, "
                f"~{el / k_file * (len(files) - k_file) / 60:.0f} min left")
    bad = sorted(s for s, v in pairs.items() if len(v) > 1)
    if bad:
        raise SampleConflict(f"build: {len(bad)} sample(s) with two (plate, drug) pairs in the expression files of "
                             f"plate group {name}: " + _names([f"{s} {sorted(pairs[s])}" for s in bad]))
    if n_rows and float(acc.max(initial=0.0)) > COUNT_MAX:
        raise CountOverflow(f"build: a summed count of plate group {name} is above {COUNT_MAX:,} (2**24), where "
                            "float32 sums are no longer exact")
    if n_out and not allow_overflow:
        ids = ", ".join(str(x) for x in sorted(out_ids)[:SHOW])
        raise TokenOverflow(f"build: {n_out:,} list entries of plate group {name} have a token id outside 0..{G - 1} "
                            f"of the gene metadata (ids {ids}; first in {common.printable(out_file)}; summed value "
                            f"{v_out:g}); give --allow-token-overflow to leave them out and record their count")
    key_list = list(keys)
    out, rel = _rel_of(pb, P["npy"])
    common.write_array(acc, out, rel)
    del acc
    smp = np.array([k.split("\t", 1)[0] for k in key_list], dtype=object)
    lid = np.array([k.split("\t", 1)[1] for k in key_list], dtype=object)
    tot = np.zeros(n_rows, dtype=np.float64)
    if n_rows:
        m = np.load(P["npy"], mmap_mode="r")
        for i in range(0, n_rows, 512):
            tot[i:i + 512] = np.asarray(m[i:i + 512]).sum(axis=1, dtype=np.float64)
        common.close_memmap(m)
        del m
    prof = pd.DataFrame({"row": np.arange(n_rows, dtype=np.int32), "sample": smp, "cell_line_id": lid,
                         "no_line_id": lid == "", "n_cells": ncell, "n_genes": ngen, "total_counts": tot})
    common.write_table(prof, *_rel_of(pb, P["profiles"]))
    bcd = pd.DataFrame([(s, f, v, c) for (s, f, v), c in sorted(bc.items())],
                       columns=["sample", "field", "value", "n"])
    bcd = bcd.astype({"sample": object, "field": np.int8, "value": np.float64, "n": np.int64})
    common.write_table(bcd, *_rel_of(pb, P["barcodes"]))
    sc = pd.DataFrame({"sample": smp, "n_cells": ncell}).groupby("sample", sort=False)["n_cells"].sum()
    smap = pd.DataFrame({"sample": list(sc.index), "plate": [sorted(pairs[s])[0][0] for s in sc.index],
                         "drug": [sorted(pairs[s])[0][1] for s in sc.index], "n_cells": sc.to_numpy(np.int64)})
    smap["sample"] = smap["sample"].astype(object)
    common.write_table(smap, *_rel_of(pb, P["samples"]))
    rec = {"files": list(files), "n_cells": int(cells), "n_entries": int(n_entries),
           "n_entries_outside_token_range": int(n_out), "value_outside_token_range": float(v_out),
           "entry0": {"token_ids": {str(k): int(v) for k, v in sorted(e0.items())},
                      "value_min": e0_min if e0 else None, "value_max": e0_max if e0 else None},
           "line_id_missing": {"null": int(n_null), "text": int(n_text)}}
    common.write_json(rec, P["build"])
    _write_text(P["files"], want)
    return dict(rec, gid=gid, plate=name, reused=False)


def check_extra_groups(pb, n_groups, source):
    """Plate groups numbered n_groups and above belong to an earlier build that found more plates. The build stops
    rather than delete them: files that are missing now (an unfinished download, a folder of files in flight) must
    never cost finished plates."""
    extra = [f for f in glob.glob(os.path.join(pb, "group*_profiles.csv"))
             if int(re.search(r"group(\d+)_", os.path.basename(f)).group(1)) >= n_groups]
    if extra:
        raise SystemExit(f"build: {pb} holds {len(extra)} more plate groups than the {n_groups} plates found in "
                         f"{source}. Nothing was deleted. If those files are complete and the earlier build should "
                         f"go, delete {pb} (or use a new --out) and run again.")


def expected_files(exprs):
    """(total, missing): Tahoe names its expression files train-NNNNN-of-TOTAL.parquet; (None, 0) without such names."""
    seen = defaultdict(set)
    for f in exprs:
        m = OF_RE.search(os.path.basename(f))
        if m:
            seen[int(m.group(2))].add(int(m.group(1)))
    if not seen:
        return None, 0
    total = max(seen)
    return total, total - len(seen[total])


_JOB = []                       # Windows: the job object of this process (its handle is never closed)


def _tie_children_to_this_process():
    """Windows: put this process in a job object with JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE. Its handle closes only
    when this process ends - however it ends - and then every process of the job ends too: the build's workers
    (multiprocessing starts them with no job of their own, and a worker notices a vanished parent only between
    plates) and their curl downloads. Elsewhere, or when it cannot be done, nothing (False): Ctrl-C reaches every
    process of the console, `tahoe stop` the process group."""
    if os.name != "nt":
        return False
    if _JOB:
        return True
    try:
        import ctypes
        from ctypes import wintypes

        class Basic(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", ctypes.c_uint64 * 6),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        job = k32.CreateJobObjectW(None, None)
        if not job:
            raise OSError(ctypes.get_last_error(), "CreateJobObject failed")
        info = Extended()
        info.BasicLimitInformation.LimitFlags = 0x2000                    # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not (k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))   # ExtendedLimit
                and k32.AssignProcessToJobObject(job, k32.GetCurrentProcess())):
            err = ctypes.get_last_error()
            k32.CloseHandle(job)
            raise OSError(err, "the job object could not be set up")
        _JOB.append(job)               # never closed by us: closing it would end this process too
        return True
    except Exception as e:  # noqa: BLE001
        log(f"  note: the worker processes could not be tied to this one ({e}): if you end this run with "
            "Stop-Process or Task Manager, end its python.exe workers too (taskkill /T /F /PID <pid> ends a process "
            "and the ones it started)")
        return False


def run_groups(jobs, workers, initializer=None, initargs=(), streamed=False):
    """Run _build_group for every plate group (gid order), `workers` at a time; with one worker in this process.
    Returns the groups' records sorted by gid.

    A process pool that loses a worker (most often: ended for lack of memory) raises instead of waiting. A group
    that fails stops the build at once; finished groups are kept for the next run (the ones still being summed are
    redone). The workers' pids go into the pipeline lock (common.note_children)."""
    from concurrent.futures import ProcessPoolExecutor, as_completed
    from concurrent.futures.process import BrokenProcessPool
    again = "run again" + (" (it continues streaming; or with --stream)" if streamed else "")
    t0, recs = time.time(), []

    def done_one(r):
        recs.append(r)
        log(f"  {r['plate']} {'already built' if r.get('reused') else 'done'} ({len(recs)}/{len(jobs)} plates, "
            f"{(time.time() - t0) / 60:.1f} min)")

    def failed(name, e):
        msg = f"{type(e).__name__}: {e}"
        log(f"  plate {name} FAILED: {msg}")
        return SystemExit(f"build: plate {name} failed ({msg}). The {len(recs)} finished plates are kept: fix the "
                          f"problem and {again} to continue.")
    if workers <= 1:
        if initializer is not None:
            initializer(*initargs)
        try:
            for j in jobs:
                try:
                    done_one(_build_group(j))
                except (BuildStop, KeyboardInterrupt):
                    raise
                except Exception as e:  # noqa: BLE001 - named, the finished groups are kept
                    raise failed(j[1], e) from e
        finally:
            if _W.get("pool") is not None:
                _W["pool"].shutdown(wait=False, cancel_futures=True)
            _W.clear()
        return sorted(recs, key=lambda r: r["gid"])
    _tie_children_to_this_process()
    ex = ProcessPoolExecutor(workers, mp_context=mp.get_context("spawn"), initializer=initializer,
                             initargs=initargs)
    try:
        futs = {ex.submit(_build_group, j): j[1] for j in jobs}
        note_children([p.pid for p in list((getattr(ex, "_processes", None) or {}).values()) if p.pid])
        for fu in as_completed(futs):
            try:
                r = fu.result()
            except BrokenProcessPool:
                raise
            except BuildStop:
                _stop_pool(ex)
                raise
            except Exception as e:  # noqa: BLE001 - any plate's failure stops the build now
                _stop_pool(ex)
                raise failed(futs[fu], e) from e
            done_one(r)
    except BrokenProcessPool:
        _stop_pool(ex)
        raise SystemExit(f"build: a worker process ended (most often it ran out of memory with {workers} plates at "
                         f"a time). The {len(recs)} finished plates are kept: run again with --workers "
                         f"{max(1, workers - 1)}" + (" --stream." if streamed else "."))
    except BaseException:
        _stop_pool(ex)
        raise
    ex.shutdown(wait=True)
    return sorted(recs, key=lambda r: r["gid"])


def _stop_pool(ex):
    """Cancel the queued plates and end the ones running (their partial sums are never written). On Windows each
    worker is ended with the processes it started (taskkill /T: its curl download), which terminate() leaves."""
    ex.shutdown(wait=False, cancel_futures=True)
    for p in list((getattr(ex, "_processes", None) or {}).values()):
        try:
            if os.name == "nt" and p.pid:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=60)
            p.terminate()
        except Exception:  # noqa: BLE001
            pass


BATCH_ENTRY_BYTES = 60             # bytes per list entry of a batch in a worker (measured at real width)
WORKER_MODULES_GB = 0.15           # imported modules of a spawned worker process (beside its interpreter)


def worker_bytes(G):
    """Bytes one build worker holds: one plate's accumulator at the REAL_DIMS profile rows per plate, the batch
    buffers, and (a spawned process) its own interpreter and modules."""
    rows = math.ceil(common.REAL_DIMS.NP / common.REAL_DIMS.P)
    return rows * int(G) * 4 + BUILD_BATCH_ENTRIES * BATCH_ENTRY_BYTES + round((common.INTERPRETER_GB
                                                                                + WORKER_MODULES_GB) * 1e9)


def _workers(args, n_groups, G):
    """--workers when given; else as many as the memory holds (worker_bytes each, beside the main process's modules),
    at most the CPUs; TAHOEMAP_TEST_CHUNKS=min gives 1."""
    w = int(getattr(args, "workers", 0) or 0)
    if w:
        return max(1, min(w, n_groups))
    mem = getattr(args, "memory_gb", None) or common.memory_gb_default()
    k = common.chunk_size(mem, worker_bytes(G), n_groups, fixed_gb=0.15, share=1.0)
    return max(1, min(k, os.cpu_count() or 1, n_groups))


def _gene_g(idx):
    gm, miss = T.read_tables_checked(idx.get("gene") or [], GENE_COLS)
    if gm is None or "token_id" not in gm:
        raise SystemExit("Gene metadata (token_id -> gene_symbol) not found" + T.REINDEX_HINT)
    return int(pd.to_numeric(gm["token_id"]).max()) + 1, miss


NOT_COPIED_KEY = b"tahoemap_columns_not_copied"   # schema metadata of the copy: the names left out (JSON list)


def _drop_not_copied(meta_dir):
    """The streamed copy of the drug metadata without the columns named *-notes-approval (never read: only the other
    columns are read and written back). The names left out are kept in the copy's schema metadata, so a later build
    that finds the copy without them still records them. Returns the names left out."""
    import json
    p = os.path.join(meta_dir, "drug_metadata.parquet")
    if not os.path.exists(p):
        return []
    sch = _pq.read_schema(p)
    names = sch.names
    drop = [c for c in names if c.endswith(NOT_COPIED_SUFFIX)]
    kept = []
    try:
        kept = [str(x) for x in json.loads((sch.metadata or {}).get(NOT_COPIED_KEY, b"[]").decode())]
    except (ValueError, UnicodeDecodeError):
        kept = []
    if drop:
        tbl = _pq.read_table(p, columns=[c for c in names if c not in drop])
        meta = dict(tbl.schema.metadata or {})
        meta[NOT_COPIED_KEY] = json.dumps(sorted(set(kept) | set(drop))).encode()
        tmp = p + ".tmp"
        _pq.write_table(tbl.replace_schema_metadata(meta), tmp)
        del tbl
        common.replace_file(tmp, p)
    return sorted(set(kept) | set(drop))


def build(args, hf_dir):
    """The streamed build: args.out = <OUT>/atlas; hf_dir holds metadata/, the plate map and the files in flight.
    New options are read with getattr (allow_partial, layout, allow_token_overflow, memory_gb, data)."""
    pb = os.path.join(args.out, "pseudobulk")
    os.makedirs(pb, exist_ok=True)
    fetch_metadata(os.path.join(hf_dir, "metadata"))
    dropped = _drop_not_copied(os.path.join(hf_dir, "metadata"))
    root = os.path.join(hf_dir, IN_FLIGHT)
    os.makedirs(root, exist_ok=True)
    mark_output(root)                                        # the files in flight are never indexed as the data
    clear_in_flight(root)
    tmp = os.path.join(root, str(os.getpid()))              # this build's own: a file an earlier build still holds
    os.makedirs(tmp, exist_ok=True)                          # never blocks it or collides with it
    idx = T.discover(hf_dir, args.out, refresh=True)
    G, gmiss = _gene_g(idx)
    names, source = list_files()
    limit = int(getattr(args, "limit_files", 0) or 0)
    expected = N_FILES_STREAMED if source != "api" else max(N_FILES_STREAMED, len(names))
    missing = max(0, expected - len(names))
    partial = bool(missing) and not limit                    # as the local build (10-core 2.2 step 6, CORE-46)
    if partial and not getattr(args, "allow_partial", False):
        raise SystemExit(f"build: the Hugging Face file list ({source}) names {len(names):,} of the {expected:,} "
                         f"expression files ({missing:,} missing). Run again later, or add --allow-partial to build "
                         f"from the {len(names):,} files listed (the build is redone once the rest are there).")
    if partial:
        log(f"{missing:,} of the {expected:,} expression files are missing from the file list; building from the "
            f"{len(names):,} listed (--allow-partial)")
    rels = names[:limit] if limit else names
    pmap_path = os.path.join(hf_dir, FILE_PLATES)
    pmap = common.read_json(pmap_path, {}) or {}
    todo = [r for r in rels if r not in pmap]
    if todo:
        log(f"Finding the plate of {len(todo)} files from their footers ...")
        with ThreadPoolExecutor(24) as ex:
            for r, p in ex.map(plate_of, todo):
                pmap[r] = p
                common.write_json(pmap, pmap_path)
    by_plate = defaultdict(list)
    for r in rels:
        by_plate[pmap[r]].append(REPO + r)
    plates = sorted(by_plate, key=lambda p: (-len(by_plate[p]) * HF_FILE_BYTES, p))
    next_of = {}
    for p in plates:
        for a, b in zip(by_plate[p], by_plate[p][1:]):
            next_of[a] = b
    allow = bool(getattr(args, "allow_token_overflow", False))
    bs = int(getattr(args, "batch_size", 20000) or 20000)
    jobs = [(gid, p, by_plate[p], G, pb, bs, allow) for gid, p in enumerate(plates)]
    check_extra_groups(pb, len(jobs), "the Hugging Face file list" + (f" (--limit-files {limit})" if limit else ""))
    workers = _workers(args, len(jobs), G)
    log(f"{len(rels)} files on {len(plates)} plates, streamed from Hugging Face -> one group per plate, "
        f"{workers} at a time")
    recs = run_groups(jobs, workers, initializer=_init_worker, initargs=(next_of, tmp), streamed=True)
    left = []
    for f in glob.glob(os.path.join(tmp, "*")):              # the last file of each plate
        try:
            common.remove_file(f)
        except OSError:
            left.append(f)
    if left:
        log(f"  {len(left)} finished file(s) could not be deleted from {tmp}; delete them by hand")
    else:
        try:
            os.rmdir(tmp)
        except OSError:
            pass
    finish_build(args, idx, recs, G, how="streamed", n_files=len(rels), expected=expected,
                 missing=missing, partial=partial, source=source,
                 extra={"source_columns_not_copied": dropped, "gene_columns_missing": gmiss})


def build_local(args):
    """The build from local files: the expression files of the index (sorted by normalized path), one group per
    plate, `workers` at a time."""
    pb = os.path.join(args.out, "pseudobulk")
    os.makedirs(pb, exist_ok=True)
    idx = T.discover(args.data, args.out, refresh=bool(getattr(args, "reindex", False)))
    exprs = [f for f in idx["expression"] if IN_FLIGHT not in os.path.normpath(f).split(os.sep)]
    if not exprs:
        raise SystemExit("No expression parquet files found under " + common.printable(os.path.abspath(args.data))
                         + T.REINDEX_HINT)
    total, missing = expected_files(exprs)
    limit = int(getattr(args, "limit_files", 0) or 0)
    partial = bool(missing) and not limit
    if partial and not getattr(args, "allow_partial", False):
        raise SystemExit(f"build: {missing:,} of the {total:,} expression files are missing under "
                         f"{common.printable(os.path.abspath(args.data))} (is the download unfinished?). Finish it "
                         f"('tahoe download' resumes it) and run again, or add --allow-partial to build from the "
                         f"{len(exprs):,} files there (the build is redone once the rest are there).")
    if partial:
        log(f"{missing:,} of the {total:,} expression files are missing; building from the {len(exprs):,} there "
            "(--allow-partial)")
    if limit:
        exprs = exprs[:limit]
    G, gmiss = _gene_g(idx)
    log(f"Finding the plate of each of {len(exprs)} files ...")
    with ThreadPoolExecutor(max(1, min(16, len(exprs)))) as ex:
        fplate = dict(ex.map(file_plate, exprs))
    by_plate = defaultdict(list)
    for f in exprs:
        by_plate[fplate[f]].append(f)
    size = {p: sum(os.path.getsize(f) for f in fs) for p, fs in by_plate.items()}
    plates = sorted(by_plate, key=lambda p: (-size[p], p))
    allow = bool(getattr(args, "allow_token_overflow", False))
    bs = int(getattr(args, "batch_size", 20000) or 20000)
    jobs = [(gid, p, by_plate[p], G, pb, bs, allow) for gid, p in enumerate(plates)]
    check_extra_groups(pb, len(jobs), f"the {len(exprs)} files under {common.printable(os.path.abspath(args.data))}")
    workers = _workers(args, len(jobs), G)
    log(f"{len(exprs)} files on {len(by_plate)} plates -> one group per plate, {workers} at a time")
    if not getattr(args, "workers", 0) and workers > 2 and T.disk_kind(args.data) == "hdd":
        log("  the data seem to sit on a hard drive: if reading is slow, stop and rerun with --workers 2")
    recs = run_groups(jobs, workers)
    finish_build(args, idx, recs, G, how="local files", n_files=len(exprs),
                 expected=total if total is not None else len(exprs), missing=missing, partial=partial,
                 source="local index", extra={"source_columns_not_copied": [], "gene_columns_missing": gmiss})


# ----------------------------------------------------------------------------- sample map and positions
def _sample_metadata(idx):
    """(per-sample metadata table indexed by sample, duplicate rows accepted, columns missing); SampleConflict when
    one sample has rows that differ in drugname_drugconc, plate or drug."""
    smd, miss = T.read_tables_checked(idx.get("sample") or [], SAMPLE_COLS)
    if smd is None or "sample" not in smd:
        return pd.DataFrame(index=pd.Index([], name="sample")), 0, {c: [] for c in sorted(set(SAMPLE_COLS))}
    smd = smd.copy()
    smd["sample"] = smd["sample"].astype(str)
    ident = [c for c in ("drugname_drugconc", "plate", "drug") if c in smd]
    txt = smd[ident].astype(str) if ident else pd.DataFrame(index=smd.index)
    n_ident = (pd.concat([smd["sample"], txt], axis=1).drop_duplicates().groupby("sample").size()
               if ident else pd.Series(dtype=int))
    bad = sorted(n_ident[n_ident > 1].index.tolist())
    if bad:
        ex = [f"{s}: " + "; ".join(sorted({" | ".join(r) for r in txt[smd["sample"] == s].itertuples(index=False)}))
              for s in bad[:SHOW]]
        raise SampleConflict(f"build: {len(bad)} sample(s) with sample metadata rows that differ in "
                             f"{', '.join(ident)}: " + _names(ex, len(bad)))
    dup = int(smd.duplicated("sample").sum())
    return smd.drop_duplicates("sample").set_index("sample"), dup, miss


def _layout_slots(path, samples):
    lay = pd.read_csv(path, dtype=str, keep_default_na=False)
    lay.columns = [c.strip().lower() for c in lay.columns]
    if "sample" not in lay:
        raise SystemExit(f"--layout {common.printable(path)}: no 'sample' column")
    lay = lay.drop_duplicates("sample").set_index("sample")
    if "slot" in lay:
        v = pd.to_numeric(lay["slot"], errors="coerce")
        if v.max() == 96 and v.min() >= 1:
            v = v - 1
        slot = v
    elif "well" in lay:
        slot = lay["well"].map(T.slot_of_well).astype(float)
    else:
        raise SystemExit(f"--layout {common.printable(path)}: a 'slot' or a 'well' column is needed")
    s = slot.reindex(samples).to_numpy(dtype=np.float64)
    ok = np.isfinite(s) & (s >= 0) & (s <= 95) & (s == np.round(s))
    return np.where(ok, s, -1).astype(np.int16)


def well_positions(samples, plate_of_sample, bcf):
    """Per barcode field 0..2 the top value of each sample (ties: the smaller value), purity, duplicates and score;
    returns (check table, chosen field or None, per-field top tables)."""
    rows, tops = [], {}
    for f in (0, 1, 2):
        g = bcf[bcf["field"] == f]
        if g.empty:
            continue
        g = g.sort_values(["sample", "n", "value"], ascending=[True, False, True], kind="mergesort")
        tot = g.groupby("sample")["n"].sum()
        first = g.drop_duplicates("sample", keep="first").set_index("sample")
        second = g[g.duplicated("sample", keep="first")].drop_duplicates("sample").set_index("sample")["n"]
        top = pd.DataFrame({"value": first["value"], "top_n": first["n"].astype(np.int64)})
        top["second_n"] = second.reindex(top.index).fillna(0).astype(np.int64)
        top["purity"] = top["top_n"] / tot.reindex(top.index)
        top = top.reindex(samples)
        pl = pd.Series(plate_of_sample, index=samples)
        dup = int(pd.DataFrame({"p": pl, "v": top["value"]}).dropna().duplicated(["p", "v"]).sum())
        pur = top["purity"]
        med = float(pur.median()) if pur.notna().any() else float("nan")
        score = med - 0.01 * dup if med == med else -math.inf
        tops[f] = top
        rows.append({"barcode_field": f + 1, "median_purity": med, "min_purity": float(pur.min()),
                     "distinct_values": int(top["value"].nunique()), "max_value": float(top["value"].max()),
                     "duplicate_positions_within_plate": dup, "score": score})
    chosen = None
    for r in rows:                                          # the highest score; ties: the lower field
        if chosen is None or r["score"] > chosen["score"]:
            chosen = r
    chk = pd.DataFrame(rows, columns=["barcode_field", "median_purity", "min_purity", "distinct_values", "max_value",
                                      "duplicate_positions_within_plate", "score"])
    chk["chosen"] = chk["barcode_field"] == (chosen["barcode_field"] if chosen else -1)
    chk = chk.drop(columns="score").astype({"barcode_field": np.int8, "median_purity": np.float64,
                                            "min_purity": np.float64, "distinct_values": np.int32,
                                            "max_value": np.float64, "duplicate_positions_within_plate": np.int32,
                                            "chosen": bool})
    return chk, (chosen["barcode_field"] - 1 if chosen else None), tops


def _read_group_tables(pb, n_groups, suffix, dtypes):
    frames = []
    for gid in range(n_groups):
        p = os.path.join(pb, f"group{gid:03d}{suffix}")
        frames.append(pd.read_csv(p, dtype=dtypes, keep_default_na=False))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def finish_build(args, idx, recs, G, how, n_files, expected, missing, partial, source, extra=None):
    """Sample map, well positions, group index and build_info.json from the group files of every group."""
    atl = args.out
    out = os.path.dirname(os.path.abspath(atl))
    pb = os.path.join(atl, "pseudobulk")
    n_groups = len(recs)
    e0 = defaultdict(int)
    vmin, vmax = [], []
    for r in recs:
        for k, v in ((r.get("entry0") or {}).get("token_ids") or {}).items():
            e0[k] += int(v)
        if (r.get("entry0") or {}).get("value_min") is not None:
            vmin.append(r["entry0"]["value_min"])
            vmax.append(r["entry0"]["value_max"])
    if len(e0) > 1:
        raise MarkerError("build: entry 0 of the cells' lists (the source's marker) holds more than one token id: "
                          + ", ".join(f"token {k}: {v:,} cells" for k, v in sorted(e0.items(), key=lambda x: x[0])))
    prof = _read_group_tables(pb, n_groups, "_profiles.csv", {"sample": str, "cell_line_id": str})
    smp = _read_group_tables(pb, n_groups, "_samples.csv", {"sample": str, "plate": str, "drug": str})
    bcf = _read_group_tables(pb, n_groups, "_barcodes.csv", {"sample": str})
    ident = smp.groupby("sample")[["plate", "drug"]].nunique()
    bad = sorted(ident[(ident["plate"] > 1) | (ident["drug"] > 1)].index.tolist())
    if bad:
        raise SampleConflict(f"build: {len(bad)} sample(s) with two (plate, drug) pairs over the plate groups: "
                             + _names(bad))
    per = smp.groupby("sample", sort=True).agg(plate=("plate", "first"), drug=("drug", "first"),
                                               n_cells=("n_cells", "sum"))
    samples = per.index.to_numpy(dtype=object)
    smd, n_dup, smiss = _sample_metadata(idx)
    smd = smd.reindex(samples)
    pairs = [T.parse_conc_pairs(x) if isinstance(x, str) else [] for x in
             (smd["drugname_drugconc"] if "drugname_drugconc" in smd else [None] * len(samples))]
    conc = np.array([p[0][0] if p else np.nan for p in pairs], dtype=np.float64)
    unit = np.array([p[0][1] if p else "" for p in pairs], dtype=object)
    units = pd.DataFrame({"drug": per["drug"].to_numpy(), "unit": unit})
    units = units[units["unit"] != ""].groupby("drug")["unit"].nunique()
    ubad = sorted(units[units > 1].index.tolist())
    if ubad:
        raise UnitConflict(f"build: {len(ubad)} drug(s) with two concentration units over their wells: " + _names(ubad))
    bcf["field"] = bcf["field"].astype(int)
    bcf = bcf.groupby(["sample", "field", "value"], as_index=False)["n"].sum()
    chk, field, tops = well_positions(list(samples), per["plate"].to_numpy(), bcf)
    lay = getattr(args, "layout", None)
    n = len(samples)
    if lay:
        slot = _layout_slots(lay, samples)
        purity = np.ones(n)
        top_n = per["n_cells"].to_numpy(np.int64)
        second_n = np.zeros(n, dtype=np.int64)
        wp_source = "layout"
    elif field is not None:
        t = tops[field]
        v = t["value"].to_numpy(dtype=np.float64)
        shift = 1.0 if np.nanmin(v) == 1 else 0.0
        s = v - shift
        ok = np.isfinite(s) & (s >= 0) & (s <= 95) & (s == np.round(s))
        slot = np.where(ok, s, -1).astype(np.int16)
        purity = t["purity"].to_numpy(dtype=np.float64)
        top_n = t["top_n"].fillna(0).to_numpy(np.int64)
        second_n = t["second_n"].fillna(0).to_numpy(np.int64)
        wp_source = f"barcode field {field + 1}"
    else:
        slot = np.full(n, -1, dtype=np.int16)
        purity = np.full(n, np.nan)
        top_n = np.zeros(n, dtype=np.int64)
        second_n = np.zeros(n, dtype=np.int64)
        wp_source = "none"
    tied = (top_n == second_n) & (top_n > 0)
    sm = pd.DataFrame({
        "sample": samples, "plate": per["plate"].to_numpy(dtype=object), "drug": per["drug"].to_numpy(dtype=object),
        "n_cells": per["n_cells"].to_numpy(np.int64), "conc_source": conc, "unit": unit,
        "n_conc_pairs": np.array([len(p) for p in pairs], dtype=np.int16),
        "conc_pairs": np.array([";".join(f"{c:.6g} {u}" for c, u in p) for p in pairs], dtype=object),
        "mean_gene_count": pd.to_numeric(smd.get("mean_gene_count", pd.Series(np.nan, index=smd.index)),
                                         errors="coerce").to_numpy(np.float64),
        "mean_tscp_count": pd.to_numeric(smd.get("mean_tscp_count", pd.Series(np.nan, index=smd.index)),
                                         errors="coerce").to_numpy(np.float64),
        "mean_pcnt_mito": pd.to_numeric(smd.get("mean_pcnt_mito", pd.Series(np.nan, index=smd.index)),
                                        errors="coerce").to_numpy(np.float64),
        "slot": slot.astype(np.int16), "well": np.array([T.well_of_slot(x) for x in slot], dtype=object),
        "slot_purity": purity.astype(np.float64), "slot_top_n": top_n, "slot_second_n": second_n,
        "slot_top_tied": tied.astype(bool)})
    common.write_table(sm, out, "atlas/sample_map.csv")
    common.write_table(chk, out, "atlas/well_position_check.csv")
    common.write_json({str(r["gid"]): r["plate"] for r in recs}, os.path.join(pb, "group_index.json"))
    lmiss = {"null": int(sum((r.get("line_id_missing") or {}).get("null", 0) for r in recs)),
             "text": int(sum((r.get("line_id_missing") or {}).get("text", 0) for r in recs))}
    pk = prof.groupby(["sample", "cell_line_id"]).ngroups if len(prof) else 0
    fin = purity[np.isfinite(purity)]
    not_read = []
    reasons = {"pseudobulk": "Tahoe's pseudobulk differential-expression table: not used by the numeric stages; "
                             "copied verbatim by xref with --with-tahoe-de",
               "per_cell_metadata": "per-cell metadata: the build reads the same per-cell fields from the expression "
                                    "files",
               "other": "a table of no class the stages read",
               "unreadable": "the file's schema could not be read"}
    for k in ("pseudobulk", "per_cell_metadata", "other", "unreadable"):
        e = {"kind": k, "files": list(idx.get(k) or []), "reason": reasons[k]}
        if k == "unreadable":
            e["errors"] = [str((idx.get("unreadable_errors") or {}).get(f, "")) for f in e["files"]]
        not_read.append(e)
    extra = dict(extra or {})
    info = {"version": VERSION, "G": int(G), "cells": int(sum(int(r["n_cells"]) for r in recs)),
            "n_profiles": int(pk), "profile_rows": int(len(prof)), "groups": n_groups, "how": how,
            "data": os.path.abspath(getattr(args, "data", "") or ""), "n_files": int(n_files),
            "n_files_expected": int(expected), "n_files_missing": int(missing), "partial": bool(partial),
            "limit_files": int(getattr(args, "limit_files", 0) or 0), "file_list_source": source,
            "well_position": {"source": wp_source,
                              "median_purity": float(np.median(fin)) if fin.size else None,
                              "min_purity": float(fin.min()) if fin.size else None,
                              "n_samples_purity_lt_0_9": int(np.sum(fin < 0.9)),
                              "n_slot_top_tied": int(tied.sum())},
            "entry0": {"token_ids": dict(sorted(e0.items())), "value_min": min(vmin) if vmin else None,
                       "value_max": max(vmax) if vmax else None},
            "line_id_missing": lmiss,
            "n_entries_outside_token_range": int(sum(int(r["n_entries_outside_token_range"]) for r in recs)),
            "value_outside_token_range": float(sum(float(r["value_outside_token_range"]) for r in recs)),
            "sample_metadata_duplicate_rows": int(n_dup),
            "source_tables_not_read": not_read,
            "source_columns_not_copied": list(extra.get("source_columns_not_copied") or []),
            "metadata_columns_missing": dict(sorted({**dict(smiss),
                                                     **dict(extra.get("gene_columns_missing") or {})}.items()))}
    common.write_json(info, os.path.join(atl, "build_info.json"))
    log(f"Build done: {info['cells']:,} cells in {info['n_profiles']:,} well x line profiles ({len(prof):,} group "
        f"rows), {len(samples)} wells ({how}); well positions from {wp_source}"
        + (f" (median purity {info['well_position']['median_purity']:.3f})" if fin.size else ""))
    return info


# ----------------------------------------------------------------------------- the stage (C2.4)
def run_stage(out, opts) -> dict:
    """The build stage: refuses a linked build folder, removes build_info.json, sample_map.csv and
    effects/complete.json first (a stopped build is never taken as complete), applies --redo, builds from local
    files or streamed (--stream), and returns the build record."""
    atl = os.path.join(out, "atlas")
    rec = common.read_json(os.path.join(atl, "reused_from.json")) or {}
    if rec.get("how") in ("symlink", "junction") or common.is_link(os.path.join(atl, "pseudobulk")):
        raise SystemExit(f"build: this output's build is linked from {rec.get('source', 'an old atlas')} "
                         "(--reuse-atlas) and is not rebuilt here, so that folder stays as it is. Run from effects "
                         "(--from effects), or use a new --out to build from the data.")
    for rel in ("build_info.json", "sample_map.csv", os.path.join("effects", "complete.json"), "reused_from.json"):
        p = os.path.join(atl, rel)
        if os.path.exists(p):
            common.remove_file(p)
    if getattr(opts, "redo", False):
        for f in sorted(glob.glob(os.path.join(atl, "pseudobulk", "group*"))):
            if os.path.isfile(f):
                common.remove_file(f)
    data = getattr(opts, "data_in", None) or getattr(opts, "data", None)
    args = SimpleNamespace(data=data, out=atl, reindex=bool(getattr(opts, "reindex", False)),
                    limit_files=int(getattr(opts, "limit_files", 0) or 0),
                    workers=int(getattr(opts, "workers", 0) or 0),
                    batch_size=int(getattr(opts, "batch_size", 20000) or 20000), layout=getattr(opts, "layout", None),
                    allow_partial=bool(getattr(opts, "allow_partial", False)),
                    allow_token_overflow=bool(getattr(opts, "allow_token_overflow", False)),
                    memory_gb=getattr(opts, "memory_gb", None))
    if getattr(opts, "stream", False):
        build(args, os.path.join(out, "hf"))
    else:
        build_local(args)
    info = common.read_json(os.path.join(atl, "build_info.json")) or {}
    from . import schema
    T.write_text_atomic(os.path.join(atl, "README.md"), schema.readme("build"))
    return {"data": info.get("data"), "n_files": info.get("n_files"), "n_files_expected": info.get("n_files_expected"),
            "n_files_missing": info.get("n_files_missing"), "n_groups": info.get("groups"),
            "n_cells": info.get("cells"), "partial": info.get("partial"), "limit_files": info.get("limit_files"),
            "file_list_source": info.get("file_list_source")}


def need(dims, opts) -> common.Need:
    """Memory and disk of the build at dims (10-core 2.4): one worker's accumulator (the profile rows of one plate)
    and batch buffers; the group files; the files in flight of a streamed build."""
    G, N, NP, P = int(dims.G), int(dims.N), int(dims.NP), max(1, int(dims.P))
    rows = math.ceil(NP / P)
    holds = {"modules imported (numpy, pandas, pyarrow)": 0.15, "acc (one plate)": rows * G * 4 / 1e9,
             "batch buffers": BUILD_BATCH_ENTRIES * BATCH_ENTRY_BYTES / 1e9,
             "barcode and key tables": NP * 3 * 64 / 1e9}
    disk = {"atlas/pseudobulk/group*.npy": NP * G * 4 + P * T.NPY_HEADER,
            "atlas/pseudobulk/group*_profiles.csv": NP * 80,
            "atlas/pseudobulk/group*_barcodes.csv": N * 3 * 128 * 24, "atlas/sample_map.csv": N * 200,
            "atlas/pseudobulk/group*_samples.csv": N * 40, "atlas/pseudobulk/group*_files.txt": N * 250,
            "atlas/pseudobulk/group*_build.json": P * 1_500, "atlas/pseudobulk/group_index.json": P * 30 + 100,
            "atlas/file_index.json": N * 300 + 10_000, "atlas/build_info.json": 20_000,
            "atlas/well_position_check.csv": 4_000, "atlas/README.md": 12_000}
    tmp = {}
    w = _workers(SimpleNamespace(workers=getattr(opts, "workers", 0),
                                 memory_gb=getattr(opts, "memory_gb", None)), P, G)
    if getattr(opts, "stream", False):
        tmp["tmp:hf/in_flight/*"] = (PREFETCH + 1) * w * HF_FILE_BYTES       # the files in flight of every worker
        disk["hf/metadata/*_metadata.parquet"] = G * 40 + N * 200 + 1_000_000
        disk["hf/file_plates.json"] = N_FILES_STREAMED * 60
    worker_gb = worker_bytes(G) / 1e9
    notes = [f"workers = min(CPUs, (memory_gb - {common.INTERPRETER_GB + 0.15:.2f}) / {worker_gb:.3f} GB) at these "
             f"dims: {w} here; memory above is one worker's (in this process); {w} workers hold about "
             f"{0.08 + 0.15 + w * worker_gb:.2f} GB"]
    return common.Need(stage="build", mem_holds=holds, disk_bytes=disk, tmp_bytes=tmp, notes=notes)
