"""tlib - helpers shared by the stages build (stream), effects (atlas_core) and tensor (package core, contract 2.0.0).

Logging and the run log, keeping the computer awake, the index of the source parquet files (classified by their
column sets), metadata readers that record missing columns, the parse of drugname_drugconc into every (conc, unit)
pair, plate positions, the robust centre and scale (one rule, 10-core 1.6) and the NaN-aware median of the stages.
Numbers depend on counts and the design only: no label text decides a value here."""

import contextlib
import glob
import math
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import time
import traceback
import warnings

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

CONTRACT = "2.0.0"

COL_BLOCK = 128                 # gene columns per block of every column chunk (a sizing unit; no value depends on it)
LINE_ID_MISSING_TEXTS = ("", "none", "nan", "<na>", "null")   # cell_line_id texts that join the no-line-id group
INDEX_VERSION = 3
MAD_TO_SD = 1.4826              # the MAD of a normal sample times this is its standard deviation
WELL_ROWS = "ABCDEFGH"

# Kept importable with their e1e107c meaning for legacy importers; the converted stages use none of them. Value:
# the package whose landing ends the need (plan/requests/core--final.md).
DEPRECATED = {"salt_base": "explorer-export", "slot_from_well": "vault", "fmt_list": "tables"}


def _to_log_file(text):
    """Append to the run log named by TAHOE_LOG_FILE (set by start_run_log; worker processes inherit it)."""
    path = os.environ.get("TAHOE_LOG_FILE")
    if path:
        try:
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(text + "\n")
        except Exception:  # noqa: BLE001  (logging must never stop a run)
            pass


def write_text_atomic(path, text):
    """Writes text (UTF-8, newline as given) to path through a temporary file and common.replace_file."""
    import pathlib

    from . import common
    tmp = path + ".tmp"
    pathlib.Path(tmp).write_bytes(text.encode("utf-8"))
    common.replace_file(tmp, path)


def log(msg):
    line = time.strftime("[%H:%M:%S] ") + str(msg)
    try:
        print(line, flush=True)
    except UnicodeEncodeError:                  # console code page without these characters (Windows)
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        try:
            print(line.encode(enc, "replace").decode(enc), flush=True)
        except Exception:  # noqa: BLE001
            pass
    except OSError:                             # console gone (closed pipe): the run log still gets the line
        if not os.environ.get("TAHOE_LOG_FILE"):
            raise
    _to_log_file(line)


def safe_console():
    """Characters the console cannot show (Windows code pages) are printed as escapes instead of crashing."""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="backslashreplace")
        except Exception:  # noqa: BLE001  (not a text stream)
            pass


def start_run_log(path, title):
    """From now on every log() line, also from worker processes (they inherit the environment), is appended to
    `path`, and so is the traceback of a crash (sys.exit messages: log_exit). Returns the absolute path."""
    path = os.path.abspath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    os.environ["TAHOE_LOG_FILE"] = path
    safe_console()
    try:
        plat = platform.platform()
    except Exception:  # noqa: BLE001
        plat = sys.platform
    v = sys.version_info
    _to_log_file(("\n" if os.path.exists(path) and os.path.getsize(path) else "")
                 + f"===== {title} started {time.strftime('%Y-%m-%d %H:%M:%S')} | Python {v.major}.{v.minor}.{v.micro}"
                 f" | {plat} =====")
    prev = sys.excepthook
    if not getattr(prev, "_tahoe", False):
        def hook(et, ev, tb):                   # the file gets the traceback; the console gets it from prev
            what = "STOPPED by Ctrl-C" if issubclass(et, KeyboardInterrupt) else \
                "CRASHED:\n" + "".join(traceback.format_exception(et, ev, tb)).rstrip()
            _to_log_file(time.strftime("[%H:%M:%S] ") + what)
            prev(et, ev, tb)
        hook._tahoe = True
        sys.excepthook = hook
    return path


def log_exit(e):
    """Write why a run stopped through sys.exit (which bypasses the excepthook) to the run log."""
    code = getattr(e, "code", None)
    if code not in (None, 0):
        _to_log_file(time.strftime("[%H:%M:%S] ") + (f"STOPPED: {code}" if isinstance(code, str)
                                                     else f"STOPPED with exit code {code}"))


@contextlib.contextmanager
def keep_awake(reason="the computation"):
    """Keep the computer from sleeping while the block runs (Windows; macOS caffeinate; Linux systemd-inhibit).
    Never raises; does nothing where it cannot. A laptop still sleeps when its lid is closed."""
    stop, how = None, ""
    try:
        if sys.platform == "win32":
            import ctypes
            f = ctypes.windll.kernel32.SetThreadExecutionState
            f.argtypes, f.restype = [ctypes.c_uint], ctypes.c_uint
            ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
            if f(ES_CONTINUOUS | ES_SYSTEM_REQUIRED):
                stop, how = (lambda: f(ES_CONTINUOUS)), "Windows"
        else:
            cmd = None
            if sys.platform == "darwin":
                if shutil.which("caffeinate"):
                    cmd = ["caffeinate", "-i", "-w", str(os.getpid())]
            elif shutil.which("systemd-inhibit"):
                # the inhibited command watches this process, so the lock goes away even if this one is killed
                cmd = ["systemd-inhibit", "--what=sleep:idle", "--who=tahoe", "--why=" + reason, "--mode=block",
                       "sh", "-c", f"while kill -0 {os.getpid()} 2>/dev/null; do sleep 15; done"]
            if cmd:
                p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
                time.sleep(0.5)
                if p.poll() is None:            # still running = the lock is held (it fails fast without a bus)
                    stop, how = (lambda: (p.terminate(), p.wait(5))), cmd[0]
    except Exception:  # noqa: BLE001
        stop = None
    if stop:
        log(f"Keeping the computer awake while {reason} runs ({how})")
    try:
        yield
    finally:
        if stop:
            try:
                stop()
            except Exception:  # noqa: BLE001
                pass


def _linux_disk_kind(dev, depth=0):
    """dev: a /sys/class/block or /sys/dev/block entry. Partitions -> their disk; dm-/md- devices -> slaves/."""
    dev = os.path.realpath(dev)
    if os.path.exists(os.path.join(dev, "partition")):
        dev = os.path.dirname(dev)
    if os.path.basename(dev).startswith("nvme"):
        return "ssd"
    slaves = os.path.join(dev, "slaves")
    under = sorted(os.listdir(slaves)) if os.path.isdir(slaves) and depth < 5 else []
    if under:
        kinds = {_linux_disk_kind(os.path.join(slaves, s), depth + 1) for s in under}
        return "hdd" if "hdd" in kinds else ("ssd" if kinds == {"ssd"} else None)
    with open(os.path.join(dev, "queue", "rotational"), encoding="utf-8") as fh:
        return {"0": "ssd", "1": "hdd"}.get(fh.read().strip())


def disk_kind(path):
    """'ssd', 'hdd' or None (unknown) for the drive holding `path`. Never raises; at most ~20 s. Only for hints:
    many cloud VMs report their SSDs as rotational."""
    try:
        if sys.platform == "win32":
            drive = os.path.splitdrive(os.path.abspath(path))[0]
            if len(drive) != 2 or drive[1] != ":":
                return None
            ps = (f"$n = (Get-Partition -DriveLetter {drive[0]} -ErrorAction Stop).DiskNumber; "
                  "$p = Get-PhysicalDisk | Where-Object { $_.DeviceId -eq \"$n\" }; "
                  "if (-not $p) { $p = Get-Disk -Number $n | Get-PhysicalDisk -ErrorAction SilentlyContinue }; "
                  "$p.MediaType")
            out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                                 capture_output=True, text=True, timeout=20).stdout
            kinds = {w.upper() for w in out.split()}
            if kinds & {"HDD", "3"}:
                return "hdd"
            return "ssd" if kinds and kinds <= {"SSD", "4", "SCM", "5"} else None
        if sys.platform == "darwin":
            mnt = os.path.abspath(path)
            while not os.path.ismount(mnt) and os.path.dirname(mnt) != mnt:
                mnt = os.path.dirname(mnt)
            out = subprocess.run(["diskutil", "info", mnt], capture_output=True, text=True, timeout=20).stdout
            m = re.search(r"Solid State:\s*(Yes|No)", out)
            return None if not m else ("ssd" if m.group(1) == "Yes" else "hdd")
        st = os.stat(path).st_dev
        return _linux_disk_kind(f"/sys/dev/block/{os.major(st)}:{os.minor(st)}")
    except Exception:  # noqa: BLE001
        return None


def py_cmd():
    """What a user types to run this Python: on Windows its path (PowerShell needs & "..." when the path has
    spaces); elsewhere 'python3' when that is this very interpreter (same folder, same file), else the full path."""
    exe = sys.executable or "python3"
    if sys.platform == "win32":
        return f'& "{exe}"' if " " in exe else exe
    p3 = shutil.which("python3")
    if p3 and os.path.realpath(p3) == os.path.realpath(exe) \
            and os.path.dirname(os.path.abspath(p3)) == os.path.dirname(os.path.abspath(exe)):
        return "python3"
    return shlex.quote(exe)


REINDEX_HINT = " (if the download finished after an earlier run, add --reindex)"


def _norm(p):
    return os.path.normcase(os.path.realpath(os.path.abspath(p)))


def data_parquets(data_abs, out_dir):
    """Every parquet file under data_abs except the outputs: out_dir and every folder below data_abs that holds a
    file_index.json or a .not_tahoe_input marker. Paths are compared as normcase(realpath) (links and case on
    Windows)."""
    skip = [_norm(out_dir) + os.sep]
    for f in (glob.glob(os.path.join(data_abs, "**", "file_index.json"), recursive=True)
              + glob.glob(os.path.join(data_abs, "**", ".not_tahoe_input"), recursive=True)):
        d = _norm(os.path.dirname(f))
        if d != _norm(data_abs):
            skip.append(d + os.sep)
    files = glob.glob(os.path.join(data_abs, "**", "*.parquet"), recursive=True)
    keep = [f for f in files if not _norm(f).startswith(tuple(skip))]
    return sorted(keep, key=_norm)


INDEX_CLASSES = ("expression", "pseudobulk", "gene", "sample", "cell_line", "drug", "per_cell_metadata", "other",
                 "unreadable")


def classify_columns(names) -> str:
    """The index class of a table from its column names (10-core 2.2 step 1)."""
    names = set(names)
    if {"genes", "expressions", "sample", "cell_line_id"} <= names:
        return "expression"
    if {"gene_name", "log2FoldChange", "drug", "plate"} <= names:
        return "pseudobulk"
    if {"token_id", "gene_symbol"} <= names:
        return "gene"
    if "BARCODE_SUB_LIB_ID" in names and "genes" not in names:
        return "per_cell_metadata"
    if {"sample", "drugname_drugconc"} <= names:
        return "sample"
    if {"Cell_ID_Cellosaur", "cell_name"} <= names:
        return "cell_line"
    if "drug" in names and "sample" not in names:
        return "drug"
    return "other"


def discover(data_dir, out_dir, refresh=False):
    """Every Tahoe table found by its columns, not its file name. Cached in out_dir/file_index.json (written
    atomically); indexed again when parquet files appeared or vanished since, or the index has another version."""
    from . import common
    os.makedirs(out_dir, exist_ok=True)
    cache = os.path.join(out_dir, "file_index.json")
    data_abs = os.path.abspath(data_dir)
    files = data_parquets(data_abs, out_dir)
    if os.path.exists(cache) and not refresh:
        idx = common.read_json(cache) or {}
        if idx.get("data_dir") == data_abs and idx.get("expression") and idx.get("version") == INDEX_VERSION:
            known = {_norm(f) for k in INDEX_CLASSES for f in (idx.get(k) or []) if isinstance(f, str)}
            now = {_norm(f) for f in files}
            new, gone = len(now - known), len(known - now)
            if not new and not gone:
                return idx
            log(f"{new} new and {gone} missing parquet files since the last index: indexing again")
    log("Indexing parquet files (reads only file footers) ...")
    idx = {"version": INDEX_VERSION, "data_dir": data_abs}
    idx.update({k: [] for k in INDEX_CLASSES})
    idx["unreadable_errors"] = {}
    for f in files:
        try:
            names = pq.read_schema(f).names
        except Exception as e:  # noqa: BLE001 - listed with the error text
            log(f"  unreadable parquet file {common.printable(f)}: {type(e).__name__}: {e}")
            idx["unreadable"].append(f)
            idx["unreadable_errors"][f] = f"{type(e).__name__}: {e}"
            continue
        idx[classify_columns(names)].append(f)
    common.write_json(idx, cache)
    log("  found: " + ", ".join(f"{k}={len(idx[k])}" for k in INDEX_CLASSES))
    return idx


def read_tables_checked(files, columns=None):
    """(table, missing): the tables of `files` concatenated with the asked columns each holds, and {column: [files]}
    of every asked column absent from at least one file (sorted). (None, {column: []} per asked column) without
    files."""
    if not files:
        return None, {c: [] for c in sorted(columns or [])}
    dfs, miss = [], {}
    for f in files:
        cols = None
        if columns is not None:
            have = set(pq.read_schema(f).names)
            cols = [c for c in columns if c in have]
            for c in columns:
                if c not in have:
                    miss.setdefault(c, []).append(f)
        dfs.append(pq.read_table(f, columns=cols).to_pandas())
    return pd.concat(dfs, ignore_index=True), {c: sorted(v) for c, v in sorted(miss.items())}


def read_tables(files, columns=None):
    """The tables of `files` concatenated (None without files); asked columns no file holds are logged."""
    df, missing = read_tables_checked(files, columns)
    if df is not None and missing:
        log(f"  metadata columns not found: {', '.join(missing)}")
    return df


def to_text(v):
    """Turn list-like / null metadata values into a plain string."""
    if v is None:
        return ""
    if isinstance(v, float) and math.isnan(v):
        return ""
    if isinstance(v, (list, tuple, np.ndarray)):
        return ", ".join(str(x) for x in v)
    return str(v)


def mem_available_gb():
    """Free memory in GB on Linux, Windows or macOS (None if it cannot be read)."""
    try:
        import psutil
        return psutil.virtual_memory().available / 1e9
    except Exception:  # noqa: BLE001
        pass
    if sys.platform == "win32":
        try:
            import ctypes

            class MEMSTAT(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            st = MEMSTAT()
            st.dwLength = ctypes.sizeof(MEMSTAT)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                return st.ullAvailPhys / 1e9
        except Exception:  # noqa: BLE001
            return None
        return None
    try:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) / 1e6
    except OSError:
        pass
    try:                                                    # macOS and other Unix: total physical memory / 2
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2e9
    except (ValueError, OSError, AttributeError):
        return None


def auto_workers():
    cpus = os.cpu_count() or 2
    mem_gb = mem_available_gb()
    w = max(1, cpus - 1)
    if mem_gb:
        w = min(w, max(1, int(mem_gb / 3)))  # ~3 GB per worker is generous
    return min(w, 48)


_PAIR_RE = re.compile(r"\(\s*(?:'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")\s*,\s*([^,()]*?)\s*,\s*"
                      r"(?:'([^']*)'|\"([^\"]*)\"|([^,()]*?))\s*\)")


def parse_conc_pairs(text) -> list:
    """Every (conc, unit) pair of a drugname_drugconc value, in source order: "[('A', 0.05, 'uM'), ('B', 1, 'uM')]"
    -> [(0.05, 'uM'), (1.0, 'uM')]; a conc that is not a number gives NaN. [] for null or text without a pair."""
    if text is None or (isinstance(text, float) and math.isnan(text)):
        return []
    out = []
    for m in _PAIR_RE.finditer(str(text)):
        raw = m.group(1).strip().strip("'\"")
        try:
            conc = float(raw)
        except ValueError:
            conc = float("nan")
        unit = next((g for g in (m.group(2), m.group(3), m.group(4)) if g is not None), "")
        out.append((conc, unit.strip()))
    return out


def slot_of_well(text) -> int:
    """Plate position 0..95 row-major ('A1' = 0, 'A12' = 11, 'H12' = 95) of a well name; -1 when it is not one."""
    m = re.match(r"^\s*([A-Ha-h])\s*0*([0-9]{1,2})\s*$", str(text))
    if not m:
        return -1
    r, c = WELL_ROWS.index(m.group(1).upper()), int(m.group(2))
    return r * 12 + c - 1 if 1 <= c <= 12 else -1


def well_of_slot(slot) -> str:
    """The well name of a plate position 0..95 ('A1' .. 'H12'); '' for -1 or any other value."""
    try:
        s = int(slot)
    except (TypeError, ValueError):
        return ""
    if 0 <= s <= 95:
        return f"{WELL_ROWS[s // 12]}{s % 12 + 1}"
    return ""


def missing_line_ids(values):
    """(missing, null) bool arrays: a cell_line_id that is null, or whose stripped lower-case text is one of
    LINE_ID_MISSING_TEXTS (missing); the null ones among them (null)."""
    s = pd.Series(values, dtype=object)
    null = s.isna().to_numpy()
    txt = s.where(~null, "").astype(str).str.strip().str.lower()
    miss = null | txt.isin(LINE_ID_MISSING_TEXTS).to_numpy()
    return miss, null


def nanmedian0(V):
    """Median over axis 0 ignoring NaN, by sorting (NaN sort last); an all-NaN column gives NaN."""
    V = np.asarray(V)
    if V.shape[0] == 0:
        return np.full(V.shape[1:], np.nan, dtype=np.float64 if V.dtype.kind != "f" else V.dtype)
    S = np.sort(V, axis=0)
    n = np.sum(~np.isnan(V), axis=0)
    lo = np.clip((n - 1) // 2, 0, V.shape[0] - 1)
    hi = np.clip(n // 2, 0, V.shape[0] - 1)
    a = np.take_along_axis(S, lo[None, ...], axis=0)[0]
    b = np.take_along_axis(S, hi[None, ...], axis=0)[0]
    out = (a + b) / 2
    return np.where(n > 0, out, np.nan).astype(out.dtype)


def robust_center_scale(M, rows):
    """(c, s, src) per column of M over the given rows, ignoring NaN: c = median; s = 1.4826 x median |x - c| where
    that is > 0 and finite (src 0), else the standard deviation (ddof 0) where > 0 (src 1), else NaN (src 2)."""
    X = np.asarray(M)[np.asarray(rows)]
    X = np.asarray(X, dtype=np.float64)
    if X.ndim == 1:
        X = X[:, None]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        c = np.nanmedian(X, axis=0) if X.shape[0] else np.full(X.shape[1:], np.nan)
        mad = MAD_TO_SD * np.nanmedian(np.abs(X - c), axis=0) if X.shape[0] else np.full(X.shape[1:], np.nan)
        sd = np.nanstd(X, axis=0) if X.shape[0] else np.full(X.shape[1:], np.nan)
    use_mad = np.isfinite(mad) & (mad > 0)
    use_sd = ~use_mad & np.isfinite(sd) & (sd > 0)
    s = np.where(use_mad, mad, np.where(use_sd, sd, np.nan))
    src = np.where(use_mad, 0, np.where(use_sd, 1, 2)).astype(np.int8)
    return c, s, src


# ----------------------------------------------------------------------------- deprecated (e1e107c meaning)
def slot_from_well(w):
    """Deprecated (vault, tables): the 1-based e1e107c slot of a well name (A1 = 1 .. H12 = 96), NaN otherwise."""
    s = slot_of_well(w)
    return float(s + 1) if s >= 0 else np.nan


def salt_base(name):
    """Deprecated: a drug name without its trailing bracketed part ('Topotecan (hydrochloride)' -> 'Topotecan'; one
    level of nested brackets)."""
    return re.sub(r"\s*\((?:[^()]|\([^()]*\))*\)\s*$", "", str(name)).strip()


def fmt_list(vals, fmt="{:.2f}"):
    """Deprecated (tables): numbers joined by ' / ', NA for a value that is not finite."""
    return " / ".join("NA" if not np.isfinite(v) else fmt.format(v) for v in vals)


# ----------------------------------------------------------------------------- reading rows of saved arrays
ROW_READ_BYTES = 16_000_000        # bytes read per block by read_npy_rows (no value depends on it)


def npy_layout(path):
    """(shape, dtype, data offset) of a C-order .npy file, from its header (the file is closed again)."""
    with open(path, "rb") as fh:
        version = np.lib.format.read_magic(fh)
        if version == (1, 0):
            shape, fortran, dtype = np.lib.format.read_array_header_1_0(fh)
        else:
            shape, fortran, dtype = np.lib.format.read_array_header_2_0(fh)
        off = fh.tell()
    if fortran:
        raise ValueError(f"{path}: Fortran-order arrays are not read here")
    return tuple(shape), np.dtype(dtype), off


def col_range(cols):
    """(c0, c1) when cols is an ascending run of consecutive column indices, else None."""
    if cols is None:
        return None
    c = np.asarray(cols, dtype=np.int64).reshape(-1)
    if c.size and int(c[-1]) - int(c[0]) + 1 == c.size and (c.size == 1 or bool(np.all(np.diff(c) == 1))):
        return int(c[0]), int(c[-1]) + 1
    return None


def iter_npy_rows(path, rows, cols=None):
    """Blocks (i, j, array) of rows[i:j] of a 2-D .npy file read with plain file reads (no memory map stays open):
    `rows` ascending, `cols` the columns kept (None: all). A run of consecutive columns that covers at most half a row
    is read as that byte range of each row only (strided reads, 10-core 4.2 step 1); other column sets read whole rows
    and keep the columns. At most ROW_READ_BYTES are read per block. The arrays keep the file's dtype."""
    shape, dt, off = npy_layout(path)
    n_cols = shape[1]
    rows = np.asarray(rows, dtype=np.int64)
    rb = n_cols * dt.itemsize
    rng = col_range(cols)
    if rng is not None and (rng[1] - rng[0]) * dt.itemsize * 2 > rb:
        rng = None
    with open(path, "rb") as fh:
        if rng is not None:
            c0, c1 = rng
            nb = (c1 - c0) * dt.itemsize
            per = max(1, ROW_READ_BYTES // max(1, nb))
            for i in range(0, rows.size, per):
                j = min(rows.size, i + per)
                blk = np.empty((j - i, c1 - c0), dtype=dt)
                for k in range(j - i):
                    fh.seek(off + int(rows[i + k]) * rb + c0 * dt.itemsize)
                    if fh.readinto(blk[k]) != nb:
                        raise OSError(f"{path}: short read at row {int(rows[i + k])}")
                yield i, j, blk
            return
        per = max(1, ROW_READ_BYTES // max(1, rb))
        i = 0
        while i < rows.size:
            j = i + 1                                       # a run of consecutive rows, at most `per` long
            while j < rows.size and j - i < per and rows[j] == rows[j - 1] + 1:
                j += 1
            fh.seek(off + int(rows[i]) * rb)
            blk = np.fromfile(fh, dtype=dt, count=(j - i) * n_cols).reshape(j - i, n_cols)
            yield i, j, (blk if cols is None else blk[:, cols])
            i = j


def token_chunks(token_of, k_cols):
    """Column chunks as runs of consecutive token ids (the group files' column order), so that a chunk reads one byte
    range of every profile row (10-core 4.2 step 1): [(gene-key columns of the chunk, their token ids)]. Every column
    is computed on its own, so the chunking changes no value."""
    tok = np.asarray(token_of, dtype=np.int64)
    order = np.argsort(tok, kind="stable")
    k = max(1, int(k_cols))
    return [(order[i:i + k], tok[order[i:i + k]]) for i in range(0, order.size, k)]


def read_npy_rows(path, rows, cols=None, into=None, at=None):
    """Rows of a 2-D .npy file (iter_npy_rows): returns float32 (len(rows), n_cols); with `into`, adds row i into
    into[at[i]] instead (np.add.at, so rows of one profile split over files are summed)."""
    rows = np.asarray(rows, dtype=np.int64)
    res = None
    if into is None:
        width = npy_layout(path)[0][1] if cols is None else len(cols)
        res = np.empty((rows.size, width), dtype=np.float32)
    for i, j, blk in iter_npy_rows(path, rows, cols):
        if into is not None:
            np.add.at(into, np.asarray(at)[i:j], blk.astype(np.float32, copy=False))
        else:
            res[i:j] = blk
    return res


# ----------------------------------------------------------------------------- disk of flag files (need(), C4.4)
NPY_HEADER = 128                   # bytes of a .npy header
RECORD_FIXED = 4_096               # bytes of an empty parquet record file (schema and footer)
RECORD_ROWS_MAX = 2_000_000        # levels up to this many positions count one record row per position


def flag_disk_bytes(stage, dims) -> dict:
    """disk_bytes entries of the flag files a stage writes at dims (C4.4), one per file, from the registry: the mask
    <id>.npy (one byte per position plus the header) when the level is dense at dims; <id>_record.parquet when the
    entry has fields or the level is sparse (one row per position counted for levels of at most RECORD_ROWS_MAX
    positions, the empty file otherwise: a sparse record holds the set positions only)."""
    from . import flags, schema
    sch = schema._merged_parts()
    res = {}
    for fid in flags.ids(stage=stage):
        e = flags.entry(fid)
        n = 1
        for a in e.level:
            n *= int(schema.dims_expr(str(sch.axes[a].size), dims) or 1)
        folder = flags.flag_folder(fid)
        dense = n <= flags.storage_dense_max()
        if dense:
            res[f"{folder}/{fid}.npy"] = n + NPY_HEADER
        if e.fields or not dense:
            row = 4 * len(e.level) + sum(np.dtype(f["dtype"]).itemsize for f in e.fields.values())
            res[f"{folder}/{fid}_record.parquet"] = RECORD_FIXED + (n * row if n <= RECORD_ROWS_MAX else 0)
    return res
