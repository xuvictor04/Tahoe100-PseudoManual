"""Shared helpers of the test programs (80-harness-docs section 1): statuses, trees and processes, toy fixtures, the
run context with the planted entities, the e1e107c tree and the browser.

Statuses (contract 8.6): PASS, FAIL, SKIP (reason required), WARN (only for the blocks listed in NON_REQUIRED_WARN),
LEGACY, RETIRED, RETIRED_PENDING. One rule maps every return value of a block to a status (`to_status`).
Contract modules are imported lazily: before the contract package has landed, a helper that needs one raises
`Skip("contract module missing: ...")`.
"""

import contextlib
import dataclasses
import gc
import glob as _glob
import hashlib
import importlib
import io
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if REPO not in sys.path:
    sys.path.insert(0, REPO)

STATUSES = ("PASS", "FAIL", "SKIP", "WARN", "LEGACY", "RETIRED", "RETIRED_PENDING")
# block id -> reason: the only blocks whose "warn" becomes WARN (80-harness-docs 1.1; every other warn is a FAIL)
NON_REQUIRED_WARN = {
    "checks::(c) the ribosome-biogenesis module: 'lowered by' an mTOR class (>= 3 of the 5)":
        "planted effect below the bound at seed 0; e1e107c baseline",
}
REQUIRED = ("land", "integration", "none")
PLATFORMS = ("any", "windows", "posix")


class Skip(Exception):
    """raise Skip("reason") inside a block: status SKIP (a non-empty reason is required)."""

    def __init__(self, reason=""):
        super().__init__(reason)
        self.reason = reason


# What a block may raise and still be one block's FAIL: every Exception and SystemExit (sys.exit of a command the
# block calls in process, a refusal of the cli); KeyboardInterrupt still ends the run.
BLOCK_ERRORS = (Exception, SystemExit)


@dataclasses.dataclass
class Result:
    test: str
    block: str
    status: str
    detail: str
    seconds: float
    required: str = "land"
    package: str = "harness"
    platform: str = "any"

    def as_dict(self):
        return dataclasses.asdict(self)


def this_platform():
    return "windows" if os.name == "nt" else "posix"


def _tb(e):
    lines = traceback.format_exception(type(e), e, e.__traceback__)
    text = "".join(lines).rstrip().splitlines()
    return "\n".join(text[-15:])


def to_status(block, value):
    """(status, detail) of a block's return value (80-harness-docs 1.1; one rule for every file)."""
    if isinstance(value, BaseException):
        if isinstance(value, Skip):
            r = value.reason
            return ("SKIP", r) if isinstance(r, str) and r.strip() else ("FAIL", "skip without a reason")
        return "FAIL", f"{type(value).__name__}: {value}\n{_tb(value)}"
    if value is True:
        return "PASS", ""
    if value is False:
        return "FAIL", ""
    if value is None:
        return "FAIL", "block returned None"
    if isinstance(value, str):
        if value.lower() == "warn":
            return _warn(block, "")
        return "FAIL", f"unrecognised return value of type str: {value[:200]!r}"
    if isinstance(value, tuple) and value:
        head = value[0]
        detail = "" if len(value) < 2 else str(value[1])
        if isinstance(head, str) and head.lower() == "skip":
            r = value[1] if len(value) > 1 else ""
            return ("SKIP", r) if isinstance(r, str) and r.strip() else ("FAIL", "skip without a reason")
        if isinstance(head, str) and head.lower() == "warn":
            return _warn(block, detail)
        if head is True or (hasattr(head, "dtype") and head.dtype == bool and bool(head)):
            return "PASS", detail
        if head is False or (hasattr(head, "dtype") and head.dtype == bool and not bool(head)):
            return "FAIL", detail
        if isinstance(head, (int,)) and head in (0, 1) and not isinstance(head, bool):
            return ("PASS" if head else "FAIL"), detail
        return "FAIL", f"unrecognised first element of type {type(head).__name__}: {detail[:200]}"
    if hasattr(value, "dtype") and getattr(value, "shape", None) == ():
        return ("PASS", "") if bool(value) else ("FAIL", "")
    return "FAIL", f"unrecognised return value of type {type(value).__name__}"


def status_pair(block, value, integration=False):
    """(status, detail) of a check that returns test_contract's (status string, detail) pair (test_contract.verdict:
    "PASS", "FAIL", "LEGACY", "SKIP"): the status as it is, LEGACY a FAIL in integration mode (contract 8.6), a SKIP
    without a reason a FAIL; any other value by to_status (requests reference--7, tables--7)."""
    if isinstance(value, tuple) and value and isinstance(value[0], str) and value[0].upper() in STATUSES:
        st = value[0].upper()
        det = "" if len(value) < 2 else str(value[1])
        if st == "LEGACY" and integration:
            return "FAIL", f"integration mode: LEGACY {det}"
        if st == "SKIP" and not det.strip():
            return "FAIL", "skip without a reason"
        return st, det
    return to_status(block, value)


def _warn(block, detail):
    if block in NON_REQUIRED_WARN:
        return "WARN", detail
    return "FAIL", f"warn from a required block: {detail}"


def run_block(block, fn, *args, required="land", package="harness", platform="any", test=None, **kwargs):
    """Runs fn(*args, **kwargs) as one block and returns its Result (an exception, SystemExit included, is a FAIL
    with its message and traceback)."""
    t0 = time.time()
    stem = test or block.split("::", 1)[0]
    if platform not in ("any", this_platform()):
        return Result(stem, block, "SKIP", f"platform: {platform} only", 0.0, "none", package, platform)
    try:
        value = fn(*args, **kwargs)
    except Skip as e:
        value = e
    except BLOCK_ERRORS as e:  # noqa: BLE001
        value = e
    status, detail = to_status(block, value)
    return Result(stem, block, status, detail, time.time() - t0, required, package, platform)


def print_result(r, stream=None):
    stream = stream or sys.stdout
    d = str(r.detail)
    if len(d) > 2000:
        d = d[:2000] + " ..."
    text = f"  [{r.status}] {r.block} -- {d}"
    try:
        stream.write(text + "\n")
    except UnicodeEncodeError:
        enc = getattr(stream, "encoding", None) or "ascii"
        stream.write(text.encode(enc, "replace").decode(enc) + "\n")
    stream.flush()


def summary(results):
    n = {s: 0 for s in STATUSES}
    for r in results:
        n[r.status] = n.get(r.status, 0) + 1
    return n


def summary_text(n):
    return ", ".join(f"{n.get(s, 0)} {s}" for s in STATUSES)


# ----------------------------------------------------------------------------------------------- trees, processes
def _norm(p):
    return os.path.normcase(os.path.realpath(os.path.abspath(str(p).replace("\\", os.sep).replace("/", os.sep))))


def is_inside(child, parent):
    """True when child is parent or lies under it (normcase + realpath; both separators accepted)."""
    c, p = _norm(child), _norm(parent)
    try:
        return os.path.commonpath([c, p]) == p
    except ValueError:                       # different drives on Windows
        return False


def _clear_readonly(func, path, _exc=None):
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass
    func(path)


_WORK_ROOTS = []                            # work folders a driver declared (remove_tree accepts paths inside them)


def add_work_root(path):
    if path and _norm(path) not in [_norm(x) for x in _WORK_ROOTS]:
        _WORK_ROOTS.append(path)


def remove_tree(path, attempts=5, wait_s=0.4):
    """shutil.rmtree that removes read-only files and retries locked ones (Windows); refuses a path outside the work
    folders and the system temp folder; a missing path is a no-op."""
    if not path or not os.path.lexists(path):
        return
    roots = list(_WORK_ROOTS) + [tempfile.gettempdir(), default_workdir()]
    if not any(is_inside(path, r) and _norm(path) != _norm(r) or _norm(path) == _norm(default_workdir())
               for r in roots):
        raise ValueError(f"remove_tree refuses {path}: not inside the work folder or {tempfile.gettempdir()}")
    if os.path.isfile(path) or os.path.islink(path):
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD) if not os.path.islink(path) else None
        os.remove(path)
        return
    last = None
    for i in range(max(1, attempts)):
        try:
            if sys.version_info >= (3, 12):
                shutil.rmtree(path, onexc=_clear_readonly)
            else:
                shutil.rmtree(path, onerror=_clear_readonly)
            return
        except FileNotFoundError:
            return
        except PermissionError as e:
            last = e
            gc.collect()
            time.sleep(wait_s)
    try:
        from tahoemap.common import in_use_text
        text = in_use_text(path, verb="delete")
    except (ImportError, TypeError):
        text = f"Cannot delete {path}: another program has a file in it open"
    raise PermissionError(text) from last


def link_tree(src, dst, exclude=None):
    """Hard-links every file of src under dst (copies where links fail: EXDEV, Windows error 17, no hard links).
    exclude(rel) -> True leaves a file out. Returns {"linked", "copied", "excluded"}."""
    n = {"linked": 0, "copied": 0, "excluded": 0}
    for root, dirs, files in os.walk(src):
        dirs.sort()
        rel_root = os.path.relpath(root, src)
        for f in sorted(files):
            rel = os.path.normpath(os.path.join(rel_root, f)) if rel_root != "." else f
            if exclude is not None and exclude(rel.replace(os.sep, "/")):
                n["excluded"] += 1
                continue
            s = os.path.join(src, rel)
            d = os.path.join(dst, rel)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            if os.path.lexists(d):
                os.remove(d)
            try:
                os.link(s, d)
                n["linked"] += 1
            except OSError:
                shutil.copy2(s, d)
                n["copied"] += 1
    return n


def replace_linked(path, write_fn):
    """Writes a changed file of a linked tree: write_fn(tmp) then os.replace (never writes into a linked source)."""
    tmp = path + ".tmp"
    write_fn(tmp)
    os.replace(tmp, path)


@dataclasses.dataclass
class RunInfo:
    code: int
    seconds: float
    peak_rss_bytes: object = None
    poll_max: dict = dataclasses.field(default_factory=dict)
    timed_out: bool = False
    peak_how: str = ""                  # how the peak was measured (printed beside every peak)


def _glob_bytes(pattern):
    """Bytes of the files a glob matches, each file counted once: a matched folder counts the files under it, and a
    recursive pattern (`dir/**` matches the folder, its subfolders and their files) no longer counts a file once per
    folder above it (review H10: the generator's data read 1.59 GB for 0.495 GB on disk)."""
    seen, tot = set(), 0
    for p in _glob.glob(pattern, recursive=True):
        files = [os.path.join(r, f) for r, _d, fs in os.walk(p) for f in fs] if os.path.isdir(p) else [p]
        for f in files:
            k = os.path.normcase(os.path.abspath(f))
            if k in seen:
                continue
            seen.add(k)
            try:
                if os.path.isfile(f):
                    tot += os.path.getsize(f)
            except OSError:
                pass
    return tot


def _kill_tree(p):
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        return
    try:
        pg = os.getpgid(p.pid)
        os.killpg(pg, signal.SIGTERM)
    except (ProcessLookupError, PermissionError, OSError):
        return
    t0 = time.time()
    while time.time() - t0 < 10:
        try:
            done = os.waitpid(p.pid, os.WNOHANG)[0]
        except ChildProcessError:
            return
        if done:
            return
        time.sleep(0.2)
    try:
        os.killpg(pg, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass


def _proc_kb(pid, field):
    """A `Vm...` line of /proc/<pid>/status in bytes, None when unreadable (no /proc, process gone, zombie)."""
    try:
        with open(f"/proc/{pid}/status", encoding="ascii", errors="replace") as fh:
            for ln in fh:
                if ln.startswith(field + ":"):
                    return int(ln.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        return None
    return None


def _proc_group(pgid):
    """Pids of the live processes of one process group (the child started with start_new_session and every
    descendant that did not leave its group), read from /proc/<pid>/stat."""
    out = []
    try:
        names = os.listdir("/proc")
    except OSError:
        return out
    for n in names:
        if not n.isdigit():
            continue
        try:
            with open(f"/proc/{n}/stat", encoding="ascii", errors="replace") as fh:
                rest = fh.read().rsplit(")", 1)[1].split()
            if int(rest[2]) == pgid:
                out.append(int(n))
        except (OSError, ValueError, IndexError):
            continue
    return out


class _TreePeak:
    """Peak memory of a child process tree on Linux, measured on the tree itself (80 1.2; review H2): every 0.05 s
    the high-water mark VmHWM of each known process (per address space, so not inherited from the parent process
    across exec) and the sum of VmRSS of the processes alive together; the group is rescanned every 0.5 s. peak() = the
    largest of the two."""

    def __init__(self, pid):
        self.pid = pid
        self.pids = {pid}
        self.hwm = None
        self.sum_rss = None
        self.last_scan = 0.0

    def sample(self):
        now = time.time()
        if now - self.last_scan >= 0.5:
            self.pids = set(_proc_group(self.pid)) | {self.pid}
            self.last_scan = now
        tot, seen = 0, False
        for q in list(self.pids):
            h = _proc_kb(q, "VmHWM")
            r = _proc_kb(q, "VmRSS")
            if h is None:
                if q != self.pid:
                    self.pids.discard(q)
                continue
            seen = True
            self.hwm = h if self.hwm is None else max(self.hwm, h)
            tot += r or 0
        if seen:
            self.sum_rss = tot if self.sum_rss is None else max(self.sum_rss, tot)

    def peak(self):
        vals = [v for v in (self.hwm, self.sum_rss) if v is not None]
        return max(vals) if vals else None


def run_streamed(argv, log, env=None, timeout_s=None, echo=False, poll_paths=None, cwd=None):
    """Runs argv with its output (stdout and stderr) appended line by line to `log` (flushed as it arrives).
    Peak memory (RunInfo.peak_rss_bytes, RunInfo.peak_how), measured on the child itself:
    - Linux: VmHWM / VmRSS of the child and its process group from /proc every 0.05 s (_TreePeak); wait4's ru_maxrss is
      used only when it exceeds the parent process's own high-water mark at start (then it cannot be the parent's memory
      inherited by the child: on Linux ru_maxrss keeps the mark of the forked copy of the parent process);
    - Windows: psutil peak_wset of the child, sampled every 0.1 s;
    - elsewhere (macOS): wait4 ru_maxrss, an upper bound that may include the parent process's memory (said in
      peak_how);
    None when nothing works (test_scale then reports SKIP for the memory rule, TESTS-172).
    poll_paths {name: glob}: the largest total size of each glob, sampled every 0.1 s (RunInfo.poll_max)."""
    os.makedirs(os.path.dirname(os.path.abspath(log)) or ".", exist_ok=True)
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        kw["start_new_session"] = True
    t0 = time.time()
    own_hwm = _proc_kb("self", "VmHWM") if sys.platform.startswith("linux") else None
    lf = open(log, "a", encoding="utf-8", errors="replace")
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace", bufsize=1, env=env, cwd=cwd or REPO, **kw)

    def reader():
        for line in p.stdout:
            lf.write(line)
            lf.flush()
            if echo:
                try:
                    sys.stdout.write(line)
                    sys.stdout.flush()
                except (UnicodeEncodeError, ValueError):
                    pass
    th = threading.Thread(target=reader, daemon=True)
    th.start()
    peak, how = None, ""
    tree = _TreePeak(p.pid) if sys.platform.startswith("linux") and os.path.isdir("/proc") else None
    polled = {k: 0 for k in (poll_paths or {})}
    last_poll = 0.0
    ps = None
    if os.name == "nt":
        try:
            import psutil
            ps = psutil.Process(p.pid)
        except Exception:  # noqa: BLE001
            ps = None
    code = None
    timed_out = False
    ru_peak = None
    while code is None:
        if tree is not None:
            tree.sample()
        if os.name != "nt" and hasattr(os, "wait4"):
            try:
                pid, status, ru = os.wait4(p.pid, os.WNOHANG)
            except ChildProcessError:
                pid, status, ru = p.pid, 0, None
            if pid:
                code = os.waitstatus_to_exitcode(status) if hasattr(os, "waitstatus_to_exitcode") else status
                p.returncode = code
                if ru is not None:
                    ru_peak = int(ru.ru_maxrss) * (1 if sys.platform == "darwin" else 1024)
                break
        else:
            rc = p.poll()
            if ps is not None:
                try:
                    peak = max(peak or 0, int(ps.memory_info().peak_wset))
                    how = "psutil peak_wset of the child, sampled every 0.1 s"
                except Exception:  # noqa: BLE001
                    pass
            if rc is not None:
                code = rc
                break
        if poll_paths and time.time() - last_poll >= 0.1:
            for k, g in poll_paths.items():
                polled[k] = max(polled[k], _glob_bytes(g))
            last_poll = time.time()
        if timeout_s is not None and time.time() - t0 > timeout_s:
            timed_out = True
            lf.write(f"\n[run_streamed] timeout after {timeout_s:.0f} s: process tree killed\n")
            lf.flush()
            _kill_tree(p)
            try:
                code = p.wait(timeout=30)
            except (subprocess.TimeoutExpired, ChildProcessError):
                code = -9
            break
        time.sleep(0.05 if tree is not None else 0.1)
    if tree is not None and tree.peak() is not None:
        peak = tree.peak()
        how = "VmHWM / VmRSS of the child's process tree from /proc, sampled every 0.05 s"
        if ru_peak is not None and own_hwm is not None and ru_peak > own_hwm * 1.02 + (8 << 20) and ru_peak > peak:
            peak = ru_peak
            how += "; wait4 ru_maxrss above the driver's own mark taken (a rise in the last sample interval)"
    elif ru_peak is not None and os.name != "nt":
        peak = ru_peak
        how = ("wait4 ru_maxrss of the child (fallback: /proc not readable; an upper bound that can include the "
               "driver's own memory)")
    th.join(timeout=30)
    lf.close()
    return RunInfo(code if code is not None else -1, time.time() - t0, peak, polled, timed_out, how)


def repo_hash8(repo=REPO):
    return hashlib.sha1(os.path.normcase(os.path.realpath(repo)).encode("utf-8")).hexdigest()[:8]


def default_workdir():
    """<tempdir>/tahoemap_test_<first 8 hex of sha1(normcase(realpath(repo root)))> (one per worktree)."""
    return os.path.join(tempfile.gettempdir(), f"tahoemap_test_{repo_hash8()}")


def workdir_from(arg=None):
    w = arg or os.environ.get("TAHOE_TEST_DIR") or default_workdir()
    w = os.path.abspath(w)
    os.makedirs(w, exist_ok=True)
    add_work_root(w)
    return w


HEAVY_LOCK = os.path.join(tempfile.gettempdir(), "tahoemap_heavy.lock")


@contextlib.contextmanager
def heavy_lock(what):
    """<tempdir>/tahoemap_heavy.lock (common.PipelineLock semantics): one real-width run on the machine at a time;
    the second waits, printing every 60 s who holds it."""
    from tahoemap import common
    lk = common.PipelineLock(tempfile.gettempdir(), what)
    lk.path = HEAVY_LOCK
    t0 = time.time()
    last = -60.0
    while True:
        ok, who = lk.acquire()
        if ok:
            break
        if time.time() - last >= 60:
            last = time.time()
            since = ""
            try:
                rec = json.load(open(HEAVY_LOCK, encoding="utf-8"))
                since = f" ({rec.get('command', '')}) since {(time.time() - t0) / 60:.0f} min"
            except (OSError, ValueError):
                pass
            print(f"waiting for {HEAVY_LOCK} held by {who}{since}", flush=True)
        time.sleep(5)
    try:
        yield
    finally:
        lk.release()


def memory_gb():
    """The --memory-gb every harness pipeline run passes: min(common.memory_gb_default(), TAHOEMAP_TEST_MEMORY_GB)
    (default 6; contract 8.2)."""
    try:
        cap = float(os.environ.get("TAHOEMAP_TEST_MEMORY_GB", "6") or 6)
    except ValueError:
        cap = 6.0
    try:
        from tahoemap import common
        dflt = float(common.memory_gb_default())
    except (ImportError, AttributeError):
        dflt = cap
    return min(dflt, cap)


# ----------------------------------------------------------------------------------------------- options
# 80-harness-docs 0.3: the base options of every harness pipeline run ("{cache}" and "{memory_gb}" filled in)
BASE_OPTIONS = ["--min-cells", "10", "--offline", "--dims", "32", "--reference-cache", "{cache}",
                "--memory-gb", "{memory_gb}"]
OPTION_EXTRA = ["--with-suite-lists", "--with-tahoe-de", "--exclude-plates", "{plate0}"]


def cli_option_strings():
    """Every option string the current cli parser accepts (contract or legacy make_parser)."""
    try:
        cli = importlib.import_module("tahoemap.cli")
        ap = cli.make_parser()
    except Exception:  # noqa: BLE001
        return set()
    out = set()
    for a in ap._actions:                                # noqa: SLF001  (argparse has no public list)
        out.update(a.option_strings)
        for sub in getattr(a, "choices", None) or {}:
            sp = (a.choices or {}).get(sub) if isinstance(a.choices, dict) else None
            for b in getattr(sp, "_actions", []):
                out.update(b.option_strings)
    return out


def fill_options(options, cache="", plate0="", memory=None, supported=None):
    """The option list with its placeholders filled; options the cli does not know are dropped and returned
    separately (before the contract lands: --memory-gb, --with-suite-lists, ...). -> (argv, dropped)."""
    mem = memory_gb() if memory is None else memory
    vals = {"{cache}": cache, "{memory_gb}": f"{mem:g}", "{plate0}": plate0}
    filled = [vals.get(x, x) for x in options]
    sup = cli_option_strings() if supported is None else supported
    out, dropped = [], []
    i = 0
    while i < len(filled):
        x = filled[i]
        takes = i + 1 < len(filled) and not str(filled[i + 1]).startswith("--")
        if x.startswith("--") and sup and x not in sup:
            dropped.append(x)
            i += 2 if takes else 1
            continue
        out.append(x)
        if takes:
            out.append(filled[i + 1])
            i += 2
        else:
            i += 1
    return out, dropped


def base_options(cache, memory=None, supported=None):
    return fill_options(BASE_OPTIONS, cache=cache, memory=memory, supported=supported)


def option_base(cache, plate0, memory=None, supported=None):
    """OPTION_BASE = BASE_OPTIONS + --with-suite-lists --with-tahoe-de --exclude-plates <label of plate index 0>."""
    return fill_options(BASE_OPTIONS + OPTION_EXTRA, cache=cache, plate0=plate0, memory=memory, supported=supported)


def contract_module(name):
    """tahoemap.<name> of the contract (schema, keys, flags, xref_registry) or Skip("contract module missing")."""
    try:
        return importlib.import_module(f"tahoemap.{name}")
    except ImportError as e:
        raise Skip(f"contract module missing: tahoemap.{name} ({e})") from e


def landed_packages():
    """schema.landed_packages() once the contract has landed; else the marker files of tahoemap/schema_parts/."""
    try:
        schema = importlib.import_module("tahoemap.schema")
        return set(schema.landed_packages())
    except Exception:  # noqa: BLE001
        d = os.path.join(REPO, "tahoemap", "schema_parts")
        if not os.path.isdir(d):
            return set()
        return {f[:-3].replace("_", "-") for f in os.listdir(d) if f.endswith(".py") and f != "__init__.py"}


def stage_converted(stage):
    """common.is_converted of the stage's module (contract 2.4); False while the contract or the module is legacy."""
    try:
        common = importlib.import_module("tahoemap.common")
        cli = importlib.import_module("tahoemap.cli")
        mods = getattr(cli, "STAGE_MODULE", None)
        if not mods or not hasattr(common, "is_converted"):
            return False
        mod = importlib.import_module(f"tahoemap.{mods[stage]}")
        return bool(common.is_converted(mod))
    except Exception:  # noqa: BLE001
        return False


def active_stages():
    common = importlib.import_module("tahoemap.common")
    if hasattr(common, "active_stages"):
        return list(common.active_stages())
    return list(common.STAGES)


# ----------------------------------------------------------------------------------------------- toy fixtures
# a copy of tests/test_tables_rules.py's toy constants (tables keeps its own copy; TESTS-237)
G = 320
DRUGS = {   # drug: (well, moa_fine)
    "Adrug": ("A1", ""), "Bsource": ("A2", ""),                    # A 0.5 copies B: artifact (B shows it elsewhere)
    "Cfar": ("H12", ""),                                            # C 0.5 copies B from far away: no tier
    "Ddrug": ("C1", ""), "Fsource": ("C2", ""),                     # D 5 copies F at its top dose: top dose
    "Edrug": ("E1", "Kinase X inhibitor"), "Gsource": ("E2", "Kinase X inhibitor"),   # E 5: same mechanism
    "Hdrug": ("G1", ""), "Kdrug": ("G2", ""),                       # H 0.5 and K 0.5 share a local signal: both
    "Mdrug": ("A11", "Kinase Y inhibitor"), "Nsource": ("A12", "Kinase Y inhibitor"),   # M 0.05: never exempted
}
DOSES = (0.05, 0.5, 5.0)
SIG = {"Bsource": range(0, 60), "Fsource": range(60, 120), "Gsource": range(120, 180), "Nsource": range(260, 320)}


def toy_tables():
    """A copy of tests/test_tables_rules.py::toy with its constants: (dd, wells, sig, z, ix) unchanged."""
    import numpy as np
    import pandas as pd
    rows, wells = [], []
    for name, (well, moa) in DRUGS.items():
        for k, c in enumerate(DOSES):
            d = len(rows)
            rows.append({"drug": name, "dose": f"{c:g}", "conc": c, "flags": "", "moa_fine": moa, "targets": ""})
            wells.append({"plate": f"plate{k + 1}", "well": well, "is_dmso": False, "used_in_drugdose": True,
                          "drugdose_row": d, "unreliable_plate": False})
    for p in ("plate1", "plate2", "plate3"):
        wells.append({"plate": p, "well": "H11", "is_dmso": True, "used_in_drugdose": False, "drugdose_row": -1,
                      "unreliable_plate": False})
    dd = pd.DataFrame(rows)
    z = np.zeros((len(dd), G), dtype=np.float32)
    ix = {(r["drug"], r["conc"]): i for i, r in dd.iterrows()}
    for src, gs in SIG.items():                        # sources: their signature at every dose
        for c in DOSES:
            z[ix[(src, c)], list(gs)] = 8.0
    z[ix[("Adrug", 0.5)], 0:40] = 4.0                  # copies of 40 of the source's 60 genes
    z[ix[("Adrug", 0.5)], 40:60] = 0.5                 # weak, same sign: carries the token too (the source moves them)
    z[ix[("Adrug", 0.5)], 300] = -0.5                  # a gene the source does not move: no token
    z[ix[("Cfar", 0.5)], 0:40] = 4.0
    z[ix[("Ddrug", 5.0)], 60:100] = 4.0
    z[ix[("Edrug", 5.0)], 120:160] = 4.0
    z[ix[("Hdrug", 0.5)], 180:220] = 4.0               # a local signal on plate2 G1 / G2 only
    z[ix[("Kdrug", 0.5)], 180:230] = 8.0
    z[ix[("Mdrug", 0.05)], 260:300] = 4.0
    sig = (np.abs(z) >= 3.0).astype(np.int8) * np.sign(z).astype(np.int8)
    return dd, pd.DataFrame(wells), sig, z, ix


def write_toy_parts(out, rel, df, key, rows_per_group):
    """A partitioned toy table through common.PartWriter only (the contract's _parts.json format)."""
    common = importlib.import_module("tahoemap.common")
    if not hasattr(common, "PartWriter"):
        raise Skip("contract module missing: tahoemap.common.PartWriter")
    df = df.sort_values(key, kind="stable").reset_index(drop=True)
    w = common.PartWriter(out, rel, key)
    for a in range(0, len(df), max(1, rows_per_group)):
        w.write(df.iloc[a:a + rows_per_group])
    w.close()


# ----------------------------------------------------------------------------------------------- run context
class Planted:
    """Planted entities by base identity (80-harness-docs 1.4): gene = base token_id (int); drug = base drug label;
    dd = (base drug label, conc); line = base cell_line_id; plate = base plate label; well = (base plate label, well
    name); sample = base sample label. A missing identity raises KeyError (no fallback value)."""

    ENTITY_FIELDS = {"gene": "symbol", "drug": "drug", "line": "cell_line_id", "plate": "plate_label",
                     "well": "sample", "sample": "sample"}

    def __init__(self, data, out=None):
        self.data = data
        self.out = out
        with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
            self.truth = json.load(fh)
        rm = os.path.join(data, "relabel_map.json")
        self.relabel = None
        if os.path.exists(rm):
            with open(rm, encoding="utf-8") as fh:
                self.relabel = json.load(fh)
        gen = self.truth.get("generator")
        labels_of = gen.get("labels_of", "base") if isinstance(gen, dict) else "base"
        self.mapping = self.relabel is not None and labels_of == "base"
        self._index = {}

    def _map(self, entity, field):
        if not self.mapping:
            return {}
        maps = self.relabel.get("maps", {})
        if entity == "dd":
            entity, field = "drug", "drug"
        if entity == "sample":
            entity = "well"
        return maps.get(entity, {}).get(field, {})

    def label(self, entity, field, base_value):
        m = self._map(entity, field)
        return m.get(str(base_value), base_value) if m else base_value

    def token(self, base_token_id):
        m = self._map("gene", "token_id")
        return int(m.get(str(int(base_token_id)), base_token_id)) if m else int(base_token_id)

    def section(self, name):
        """A truth section with every label string mapped to this folder's labels."""
        if name not in self.truth:
            raise KeyError(f"{name}: not in ground_truth.json")
        sec = self.truth[name]
        if not self.mapping:
            return sec
        flat = {}
        for ent, fields in self.relabel.get("maps", {}).items():
            for f, m in fields.items():
                if f != "token_id":
                    flat.update(m)

        def walk(x):
            if isinstance(x, str):
                return flat.get(x, x)
            if isinstance(x, list):
                return [walk(v) for v in x]
            if isinstance(x, dict):
                return {flat.get(k, k): walk(v) for k, v in x.items()}
            return x
        return walk(sec)

    def _table(self, entity):
        if entity in self._index:
            return self._index[entity]
        if self.out is None:
            raise KeyError(f"{entity}: no output folder given")
        tab = None
        try:
            keys = importlib.import_module("tahoemap.keys")
            ent = {"sample": "well"}.get(entity, entity)
            tab = ("keys", keys.read(self.out, ent))
        except Exception:  # noqa: BLE001
            tab = None
        if tab is None:
            import pandas as pd
            fx = os.path.join(self.out, "atlas", "effects")
            files = {"gene": "genes.csv", "line": "lines.csv", "dd": "drugdose.csv", "well": "wells.csv",
                     "sample": "wells.csv", "drug": "drugdose.csv", "plate": "plates.csv"}
            path = os.path.join(fx, files[entity])
            if not os.path.exists(path):
                raise KeyError(f"{entity}: {path} missing")
            tab = ("legacy", pd.read_csv(path, keep_default_na=False))
        self._index[entity] = tab
        return tab

    def index(self, entity, base_identity):
        """The entity's index in OUT (converted outputs: keys tables; before core lands: the e1e107c files)."""
        kind, t = self._table(entity)
        if entity == "gene":
            tok = self.token(int(base_identity))
            col = "token_id" if kind == "keys" else "token"
            hit = t.index[t[col].astype("int64") == tok]
            idx_col = "col"
        elif entity == "line":
            lab = self.label("line", "cell_line_id", base_identity)
            hit = t.index[t["cell_line_id"].astype(str) == str(lab)]
            idx_col = "line" if kind == "keys" else None
        elif entity == "plate":
            lab = self.label("plate", "plate_label", base_identity)
            c = "plate_label" if kind == "keys" else ("plate" if "plate" in t.columns else t.columns[0])
            hit = t.index[t[c].astype(str) == str(lab)]
            idx_col = "plate" if kind == "keys" else None
        elif entity in ("well", "sample"):
            if entity == "well":
                plate, well = base_identity
                lay = [x for x in self.truth.get("layout", []) if x.get("plate") == plate and x.get("well") == well]
                if not lay:
                    raise KeyError(f"well: {base_identity} not in ground_truth.json layout")
                sample = lay[0]["sample"]
            else:
                sample = base_identity
            lab = self.label("well", "sample", sample)
            hit = t.index[t["sample"].astype(str) == str(lab)]
            idx_col = "w" if kind == "keys" else None
        elif entity == "dd":
            drug, conc = base_identity
            lab = self.label("drug", "drug", drug)
            hit = t.index[(t["drug"].astype(str) == str(lab)) &
                          (abs(t["conc"].astype(float) - float(conc)) <= 1e-9 * max(1.0, abs(float(conc))))]
            idx_col = "dd" if kind == "keys" else None
        elif entity == "drug":
            lab = self.label("drug", "drug", base_identity)
            if kind == "keys":
                hit = t.index[t["drug"].astype(str) == str(lab)]
                idx_col = "drug_rank"
            else:
                names = list(dict.fromkeys(t["drug"].astype(str)))
                if str(lab) not in names:
                    raise KeyError(f"drug: {base_identity} not in drugdose.csv")
                return names.index(str(lab))
        else:
            raise KeyError(f"unknown entity {entity}")
        if len(hit) == 0:
            raise KeyError(f"{entity}: {base_identity} not in the {kind} table of {self.out}")
        i = hit[0]
        return int(t.loc[i, idx_col]) if idx_col and idx_col in t.columns else int(i)

    def key(self, entity, base_identity):
        return self.index(entity, base_identity)

    def _literal_map(self, entity, field):
        """The relabel map of entity.field whenever the folder is a variant: names written in test code (gene symbols,
        cell names) are base labels whatever the truth's labels_of says."""
        if self.relabel is None:
            return {}
        return self.relabel.get("maps", {}).get(entity, {}).get(field, {})

    def symbol(self, base_symbol):
        """The gene symbol in this data folder for a base symbol written in test code."""
        m = self._literal_map("gene", "symbol")
        return m.get(str(base_symbol), base_symbol)

    def base_symbol(self, symbol):
        """The base symbol of a gene symbol of this data folder (inverse of symbol(); identity on a base folder)."""
        m = self._literal_map("gene", "symbol")
        if not m:
            return symbol
        if not hasattr(self, "_inv_symbol"):
            self._inv_symbol = {v: k for k, v in m.items()}
        return self._inv_symbol.get(str(symbol), symbol)

    def cell_name(self, base_name):
        """The cell name in this data folder for a base cell name written in test code."""
        m = self._literal_map("line", "cell_name")
        return m.get(str(base_name), base_name)


@dataclasses.dataclass
class Ctx:
    repo: str
    workdir: str
    seed: int
    data: str
    out: str
    truth: dict
    integration: bool
    variant: str = ""
    log_dir: str = ""
    pipeline_ok: bool = True
    landed: set = dataclasses.field(default_factory=set)

    def planted(self):
        return Planted(self.data, self.out)

    def run(self, argv, log, **kw):
        kw.setdefault("cwd", self.repo)
        return run_streamed(argv, log, **kw)


# ----------------------------------------------------------------------------------------------- e1e107c, browser
E1E107C = "e1e107c"


def e1e107c_tree(dest, paths=("tahoemap", "tests")):
    """The e1e107c files of `paths` under dest (git archive read through tarfile; cached with a COMMIT file);
    None when the commit is not in this clone."""
    git = shutil.which("git")
    if not git:
        return None
    r = subprocess.run([git, "-C", REPO, "rev-parse", "--verify", "-q", f"{E1E107C}^{{commit}}"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return None
    full = r.stdout.strip()
    mark = os.path.join(dest, "COMMIT")
    want = full + "\n" + ",".join(paths)
    if os.path.exists(mark) and open(mark, encoding="utf-8").read() == want:
        return dest
    if os.path.isdir(dest):
        remove_tree(dest)
    os.makedirs(dest, exist_ok=True)
    p = subprocess.run([git, "-C", REPO, "archive", "--format=tar", full, *paths], capture_output=True)
    if p.returncode != 0:
        return None
    with tarfile.open(fileobj=io.BytesIO(p.stdout), mode="r:") as tf:
        if sys.version_info >= (3, 12):
            tf.extractall(dest, filter="data")
        else:
            tf.extractall(dest)                                         # noqa: S202 (our own repository)
    with open(mark, "w", encoding="utf-8") as fh:
        fh.write(want)
    return dest


BROWSER_PATHS = ("google-chrome", "chromium", "chromium-browser", "msedge")


def browser_executable():
    p = os.environ.get("TAHOEMAP_BROWSER")
    if p and os.path.exists(p):
        return p
    for name in BROWSER_PATHS:
        w = shutil.which(name)
        if w:
            return w
    if os.name == "nt":
        for env, rel in (("ProgramFiles", r"Google\Chrome\Application\chrome.exe"),
                         ("ProgramFiles(x86)", r"Microsoft\Edge\Application\msedge.exe")):
            base = os.environ.get(env)
            if base and os.path.exists(os.path.join(base, rel)):
                return os.path.join(base, rel)
    return None


def playwright_available():
    try:
        importlib.import_module("playwright.sync_api")
        return True, ""
    except ImportError as e:
        return False, f"Playwright not installed ({e}; pip install -r tests/requirements-test.txt)"


@contextlib.contextmanager
def browser(headless=True):
    """A Playwright Browser: the bundled Chromium, else the installed Chrome / Edge; Skip("browser: ...") when
    Playwright or a browser is missing."""
    ok, why = playwright_available()
    if not ok:
        raise Skip(f"browser: {why}")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        try:
            b = pw.chromium.launch(headless=headless)
        except Exception as e:  # noqa: BLE001
            exe = browser_executable()
            if not exe:
                raise Skip(f"browser: no bundled browser and no Chrome / Edge found ({type(e).__name__})") from e
            b = pw.chromium.launch(headless=headless, executable_path=exe)
        try:
            yield b
        finally:
            b.close()


def git_state(repo=REPO):
    """(HEAD, sha1 of `git diff HEAD`) of the repository; ('', '') without git."""
    git = shutil.which("git")
    if not git:
        return "", ""
    head = subprocess.run([git, "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    diff = subprocess.run([git, "-C", repo, "diff", "HEAD"], capture_output=True).stdout
    return head, hashlib.sha1(diff).hexdigest()


def write_json(obj, path):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, default=str)
    os.replace(tmp, path)
