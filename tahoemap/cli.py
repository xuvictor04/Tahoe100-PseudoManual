"""python -m tahoemap <command> - the one-shot pipeline and the look-ups. The `tahoe` shell wrapper calls this.

    run         every stage that is missing or out of date, in order (--from, --to, --skip, --redo)
    build ... explorer     one stage (and nothing else); `direction` while it runs in the place of comparisons
    status      per stage: done, out of date (why) or not run; options in force; memory and disk of what remains;
                what runs next; folders of the output that no stage writes
    gene SYMBOL | drug NAME | line NAME | pair A B | module N     look-ups on a finished run (they write nothing)
    similar NAME [CONC]     the drug-doses of embed/drug_similarity.parquet by stored rank (cos_pooled)
    signature --up A,B [--down C,D] [--lines [L1,...]]     drug-doses ranked by score = mean clipped z over the up
                tokens minus over the down tokens, p from 1,000 expression-matched random sets
    dossier KIND NAME      the numbers of one gene, drug, drug-dose or line (writes nothing)
    duplicate DEST [--repo DIR]     copy a finished output folder (big arrays hard-linked)
    export DEST [--with-effects] [--include FILE ...] [--force]     the shareable results, ready to be committed and
                pushed to a GitHub branch (tahoemap/export.py)
    export DEST --explorer [--force] [--with-line-dd] [--github OWNER/REPO]     the explorer, ready to publish: the
                pages (GitHub Pages, branch 'site'), the data repository, and the scripts that push them

A stage is out of date when it never finished, its method or the contract changed, it ran with other values of the
options that change its results (--min-cells, --vehicle, ...: once given they stay in force for the output folder, so
a stopped run resumes with the settings it started with), an earlier stage ran again, or (reference, on a run with
network) a source did not load last time. The stage order and its legacy substitutions are common.active_stages().
"""

import argparse
import atexit
import glob
import importlib
import os
import shutil
import subprocess
import sys
import time
import warnings

from . import __version__
from . import atlas_core as A
from . import common
from . import schema
from . import stream
from . import tlib as T
from .common import (GIT_MISSING, STAGES, PipelineLock, clear_stamps_from, find_git, git_out, in_use_text, is_link,
                     log, mark_output, read_json, read_stamp, remove_file, stamp_stage, write_json)
from .schema import Option

CONTRACT = "2.0.0"

STAGE_MODULE = common.STAGE_MODULES       # stage -> module (direction: the legacy stage in the place of comparisons)
LOOKUPS = ("gene", "drug", "line", "pair", "module", "similar", "signature")
# set when a look-up has finished: `python -m tahoemap` then ends the process at once (tahoemap/__main__.py)
LOOKUP_DONE = False
EXTRA_COMMANDS = ("dossier", "duplicate", "export")   # not stages: they read a finished output
ALL_STAGES = STAGES + [s for s in common.LEGACY_STAGES.values() if s not in STAGES]
PAGES_MAX_MB = 905.0                       # explorer.PAGES_MAX_MB: the default of --pages-max-mb (MiB; 0.949 GB)
RUN_OPTIONS = "run_options.json"           # in OUT: the result options given to earlier runs
RETRY_SOURCES = ("failed", "offline")      # reference source statuses (prefixes) that a run with network retries
REUSED = "reused_from.json"                # in OUT/atlas: the --reuse-atlas source and how it is linked
JOB_PID = ".job.pid"                       # in OUT: the background job's pid (written by the `tahoe` wrapper)
JOB_ENV = "TAHOE_JOB"                      # set by the wrapper for a background job
XREF_PARTS_DEFAULT = "effects,crossref,genotype"
ALIASES = {"--unreliable-plates": "--exclude-plates"}    # removed by contract--final (round 9)
EVERY = "*"                                # Option.recorded: every stage

_EXCLUDE_HELP = ("effects: plates whose wells are left out of the reference spread, the plate factor peers and the "
                 "pooled drug-dose values, written beside the values with every plate (default: none)")


def _o(flags, dest, result=(), recorded=(), switch=None, commands=(), **kw):
    return Option(flags=tuple(flags), dest=dest, kwargs=kw, result=tuple(result), recorded=tuple(recorded),
                  switch=switch, package="contract", commands=tuple(commands))


# The contract's options (2.7). kwargs go to argparse.add_argument; "_group" names the help group, "_off_help" the
# help of the second spelling of a switch.
GLOBAL_OPTIONS = [
    _o(["--data"], "data", default=None, help="Tahoe-100M folder (default $TAHOE_DATA or ~/Tahoe-100M)"),
    _o(["--out"], "out", default=None, help="output folder (default <data>/tahoemap)"),
    _o(["--stream"], "stream", action="store_true",
       help="build: read the expression files straight from Hugging Face, one at a time (no ~340 GB download; ~17 GB "
            "of disk for the build). A stopped streamed build continues streaming."),
    _o(["--reuse-atlas"], "reuse_atlas", default=None,
       help="an old tahoe_atlas.py output folder whose build to adopt (the build only; effects runs here)"),
    _o(["--reindex"], "reindex", action="store_true", help="build: index the expression files again"),
    _o(["--workers"], "workers", type=int, default=0, help="build: plates at once (default: from CPUs and memory)"),
    _o(["--batch-size"], "batch_size", type=int, default=20000, help="build: rows read at once"),
    _o(["--limit-files"], "limit_files", recorded=("build",), type=int, default=0,
       help="trial build on the first N files (own --out!)"),
    _o(["--allow-partial"], "allow_partial", action="store_true",
       help="build: build from a download with files missing (else the build stops and names them)"),
    _o(["--layout"], "layout", result=("build",), default=None, help="CSV sample,well overriding the well positions"),
    _o(["--from"], "start", default=None, help="run: start at this stage"),
    _o(["--to"], "stop", default=None, help="run: stop after this stage"),
    _o(["--skip"], "skip", recorded=(EVERY,), default=None,
       help="run: a comma list of stages not to run; later stages run and read the outputs present"),
    _o(["--redo"], "redo", action="store_true",
       help="run: redo every stage (the build sums every plate again: its finished plates are removed first)"),
    _o(["--offline"], "offline", recorded=("reference",), action="store_true",
       help="no downloads: the reference stage uses only its cache"),
    _o(["--refresh-reference"], "refresh_reference", action="store_true",
       help="run: download the public annotations again even if cached (and redo the stages after)"),
    _o(["--reference-cache"], "reference_cache", default=None,
       help="folder that keeps the reference downloads (default OUT/reference/downloads)"),
    _o(["--vehicle"], "vehicle", result=("effects",), default=None,
       help="effects: the vehicle's drug label (default: every label starting with 'DMSO')"),
    _o(["--with-suite-lists"], "with_suite_lists", result=("xref", "validate"), action="store_true",
       help="xref, validate: also the suite lists of the gene and drug sets"),
    _o(["--with-tahoe-de"], "with_tahoe_de", result=("xref",), action="store_true",
       help="xref: also Tahoe's pseudobulk DE table beside the effects"),
    _o(["--xref-parts"], "xref_parts", result=("xref",), default=XREF_PARTS_DEFAULT,
       help=f"xref: the parts to run, a comma list or 'none' (default {XREF_PARTS_DEFAULT})"),
    _o(["--memory-gb"], "memory_gb", recorded=(EVERY,), type=float, default=None,
       help="the memory the stages may use, in GB (default: 0.8 x physical memory)"),
    _o(["--exclude-plates"], "exclude_plates", result=("effects",), default=None, help=_EXCLUDE_HELP),
    _o(["--min-cells"], "min_cells", result=("effects",), type=int, default=None,
       help="effects: cells per line per well of the flag min_cells (default: the registry value, 30)"),
    _o(["--tensor-dtype"], "tensor_dtype", result=("tensor",), choices=["float32", "float16"], default="float32",
       help="tensor: storage of the per-well x line values R (float16 halves its 4.4 GB)"),
    _o(["--no-well-tensor"], "no_well_tensor", result=("tensor",), switch=("--no-well-tensor", "--well-tensor"),
       action="store_true", help="tensor: do not keep R (per well x line)",
       _off_help="tensor: keep R again after an earlier --no-well-tensor"),
    _o(["--top"], "top", default=None, _top=True,
       help="look-ups: rows of every list (default 15; similar 10; signature 25); --top all (or 0) shows every row"),
    _o(["--up"], "up", default=None,
       help="signature: the genes of the signature's up part (comma list, or @FILE with one name a line or comma "
            "separated)"),
    _o(["--down"], "down", default=None, help="signature: the genes of the signature's down part (comma list, or "
                                              "@FILE)"),
    _o(["--lines"], "lines", nargs="?", const=True, default=False, metavar="L1,...",
       help="signature: also the score per line on tensor/DDL_z, first sig_lines_top drug-doses per line both ways "
            "(every line, or the lines of a comma list)"),
    _o(["--repo"], "repo", default=None, metavar="DIR", _group="duplicate",
       help="duplicate: also clone this code repository into DIR (git clone)"),
    _o(["--with-effects"], "with_effects", action="store_true", _group="export",
       help="export: also atlas/effects (the pooled gene x drug-dose matrices, CSV tables) and atlas/reports"),
    _o(["--include"], "include", action="append", nargs="+", default=None, metavar="FILE", _group="export",
       help="export: also these files or folders, at the top of DEST (e.g. a RUN_REPORT.md)"),
    _o(["--force"], "force", action="store_true", _group="export",
       help="export: update an earlier export in DEST (only the files its MANIFEST.tsv lists are replaced or "
            "removed)"),
    _o(["--max-file-mb"], "max_file_mb", type=float, default=95.0, _group="export",
       help="export: files larger than this many MiB are not copied (GitHub refuses files over 100 MB); export "
            "--explorer: such a file stops the export"),
    _o(["--explorer"], "explorer", action="store_true", _group="export",
       help="export: the explorer instead of the results: DEST/site (the pages, for GitHub Pages), DEST/data (the "
            "data repository; hard links when on the same disk), the upload lists, publish.ps1 / publish.sh and "
            "PUBLISH.md (the one-time GitHub steps). It never runs git push"),
    _o(["--github"], "github", default=None, metavar="OWNER/REPO", _group="export",
       help="export --explorer: the GitHub repository of the pages (branch 'site'); the data go to OWNER/REPO-data "
            "(default: this code's repository, from `git remote get-url origin`)"),
    _o(["--pin-data"], "pin_data", default=None, metavar="SHA", _group="export",
       help="export DEST --explorer --pin-data SHA: point DEST/site at this commit of the data repository (rewrites "
            "site/d/hosts.js and its MANIFEST.tsv line; publish.ps1 does it)"),
    _o(["--pin-data-dd"], "pin_data_dd", default=None, metavar="SHA", _group="export",
       help="export DEST --explorer --pin-data-dd SHA: the same for the optional data_dd repository"),
]

# The stage options of e1e107c (the review group removed). A schema part's option with the same dest replaces one.
LEGACY_OPTIONS = [
    _o(["--dims"], "dims", result=("embed",), type=int, default=64, help="embed: dimensions of the vector space"),
    _o(["--min-active"], "min_active", result=("embed",), type=int, default=10,
       help="embed: significant genes a drug-dose needs"),
    _o(["--min-responsive"], "min_responsive", result=("embed",), type=int, default=5,
       help="embed: contexts with |z| >= 3 a gene needs"),
    _o(["--truth"], "truth", default=None, help="validate: ground_truth.json of synthetic test data (tests only)"),
    _o(["--site-url"], "site_url", result=("validate", "vault", "map", "explorer"), default=None, _group="explorer",
       help="the explorer's web address, which the validation report, the vault, the map, the look-ups and the "
            "explorer link to (default: the GitHub Pages address of this code's repository, "
            "https://OWNER.github.io/REPO/, read from `git remote get-url origin`; 'none': no site, the links name "
            "the local files)"),
    _o(["--data-url"], "data_url", result=("explorer",), default=None, _group="explorer",
       help="explorer: where the pages read the data repository from (default: "
            "https://raw.githubusercontent.com/OWNER/REPO-data/main/ of the same repository)"),
    _o(["--with-line-dd"], "line_dd", result=("explorer",), switch=("--with-line-dd", "--no-line-dd"),
       action="store_true", default=False, _group="explorer",
       help="explorer: also the optional volume data_dd (per drug-dose, every gene's value in every cell line; about "
            "4.3 GB on the real data); export --explorer: publish it too",
       _off_help="explorer: without data_dd again after an earlier --with-line-dd"),
    _o(["--with-pooled-r"], "pooled_r", result=("explorer",), switch=("--with-pooled-r", "--no-pooled-r"),
       action="store_true", default=False, _group="explorer",
       help="explorer: also d/pooledr.js, a helper that ranks every gene by pooled-profile correlation (about 40 MB "
            "on the real data)", _off_help="explorer: without the pooled-r helper again"),
    _o(["--pages-max-mb"], "pages_max_mb", recorded=("explorer",), type=float, default=None, _group="explorer",
       help=f"explorer: the most the web volume may hold, in MiB of 1,048,576 bytes (default {PAGES_MAX_MB:g} MiB = "
            f"{PAGES_MAX_MB * 2 ** 20 / 1e9:.3f} GB: GitHub Pages publishes sites up to 1 GB, so the default leaves "
            "about 50 MB to spare). Above it, parts move to the data volume; nothing is dropped. If moving is not "
            "enough, the stage stops and says what is too large"),
]

GROUPS = {"explorer": "explorer (the searchable web pages over every result: OUT/explorer; docs/explorer.md)",
          "duplicate": "duplicate (python -m tahoemap duplicate DEST)",
          "export": "export (python -m tahoemap export DEST: the shareable results for a GitHub branch)"}


# ----------------------------------------------------------------------------- options (2.7)
def all_options() -> list:
    """GLOBAL_OPTIONS, then LEGACY_OPTIONS without those a schema part replaces (same dest), then the parts'."""
    parts = list(schema.load().options)
    taken = {o.dest for o in parts}
    glob_dests = {o.dest for o in GLOBAL_OPTIONS}
    clash = sorted(taken & glob_dests)
    if clash:
        raise schema.SchemaError(f"schema part options repeat contract options: {clash}")
    return list(GLOBAL_OPTIONS) + [o for o in LEGACY_OPTIONS if o.dest not in taken] + parts


def _expand(stages):
    out = []
    for s in stages:
        out += ALL_STAGES if s == EVERY else [s]
    return out


def result_options() -> dict:
    """stage -> dests of the options that change its results (computed from the declarations)."""
    res = {}
    for o in all_options():
        for s in _expand(o.result):
            res.setdefault(s, ())
            if o.dest not in res[s]:
                res[s] += (o.dest,)
    if "comparisons" in res:
        res.setdefault("direction", res["comparisons"])
    return res


def recorded_options() -> dict:
    """stage -> dests of the options its stamp records without comparing them."""
    rec = {}
    for o in all_options():
        for s in _expand(o.recorded):
            rec.setdefault(s, ())
            if o.dest not in rec[s]:
                rec[s] += (o.dest,)
    return rec


def switches() -> dict:
    return {o.dest: o.switch for o in all_options() if o.switch}


def remembered() -> tuple:
    return tuple(dict.fromkeys(k for v in result_options().values() for k in v))


def __getattr__(name):
    if name == "RESULT_OPTIONS":
        return result_options()
    if name == "RECORDED_OPTIONS":
        return recorded_options()
    if name == "REMEMBERED":
        return remembered()
    if name == "SWITCHES":
        return switches()
    if name == "HARDLINK_DIRS":
        return hardlink_dirs()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def part_commands() -> dict:
    return dict(schema.load().commands)


def make_parser():
    ap = argparse.ArgumentParser(prog="tahoemap", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    cmds = ["run", "status"] + ALL_STAGES + list(LOOKUPS) + list(EXTRA_COMMANDS)
    cmds += [c for c in sorted(part_commands()) if c not in cmds]
    ap.add_argument("command", choices=cmds)
    ap.add_argument("names", nargs="*", help="look-ups: the gene / drug / line / module (pair: two genes; similar: a "
                                             "drug and, optionally, a dose); dossier: the kind and the name; "
                                             "duplicate, export: the destination folder")
    groups = {}
    stage_choices = ALL_STAGES
    for o in all_options():
        kw = dict(o.kwargs)
        grp = kw.pop("_group", None)
        off_help = kw.pop("_off_help", None)
        if kw.pop("_top", False):
            kw["type"] = top_value
        if o.dest in ("start", "stop"):
            kw["choices"] = stage_choices
        if o.dest == "memory_gb":
            kw["help"] = kw.get("help", "") + f"; here {common.memory_gb_default():.1f} GB"
        target = ap
        if grp:
            if grp not in groups:
                groups[grp] = ap.add_argument_group(GROUPS.get(grp, grp))
            target = groups[grp]
        target.add_argument(*o.flags, dest=o.dest, **kw)
        if o.switch:
            target.add_argument(o.switch[1], dest=o.dest, action="store_false", help=off_help)
        for alias, real in ALIASES.items():
            if real in o.flags:
                target.add_argument(alias, dest=o.dest, default=argparse.SUPPRESS, help=f"alias of {real}")
    return ap


def top_value(v):
    """--top: a whole number of rows, or 'all' (also 0) for every row (query.parse_top)."""
    from .query import parse_top
    try:
        return parse_top(v)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from None


def given_options(argv):
    """The result options given on this command line (the others are at their defaults)."""
    unset = object()                     # not a string: argparse would convert a string default with the option's type
    probe = make_parser()
    rem = remembered()
    probe.set_defaults(**{k: unset for k in rem})
    got = probe.parse_args(argv)
    return {k for k in rem if getattr(got, k, unset) is not unset}


def option_text(k, v):
    sw = switches()
    if k in sw:
        return sw[k][0 if v else 1]
    return f"--{k.replace('_', '-')} " + ("(default)" if v is None else repr(v) if v == "" else str(v))


def remember_options(a, given, save):
    """Result options given now are remembered for this output; the ones not given come from earlier runs.
    Sets a.set_options (the options a user chose, now or before) and returns those taken from earlier runs."""
    p = os.path.join(a.out, RUN_OPTIONS)
    rem = read_json(p) or {}
    a.set_options, earlier = set(given), []
    for k in remembered():
        if k in given:
            rem[k] = getattr(a, k)
        elif k in rem:
            setattr(a, k, rem[k])
            a.set_options.add(k)
            if rem[k] != a.defaults.get(k):
                earlier.append(option_text(k, rem[k]))
    if save and given:
        os.makedirs(a.out, exist_ok=True)
        write_json(rem, p)
    return earlier


def default_data():
    return os.path.abspath(os.path.expanduser(os.environ.get("TAHOE_DATA", "~/Tahoe-100M")))


def atlas_args(a):
    """The namespace atlas_core.cmd_build / cmd_effects (and stream.build / build_local) expect. While effects is
    legacy, --exclude-plates is passed as unreliable_plates (None keeps the legacy default of tlib)."""
    excl = getattr(a, "exclude_plates", getattr(a, "unreliable_plates", None))
    return argparse.Namespace(data=a.data_in, out=os.path.join(a.out, "atlas"), reindex=a.reindex,
                              limit_files=a.limit_files, workers=a.workers, batch_size=a.batch_size,
                              layout=a.layout, unreliable_plates=excl, min_cells=a.min_cells,
                              allow_partial=a.allow_partial)


def build_complete(out):
    atl = os.path.join(out, "atlas")
    info = read_json(os.path.join(atl, "build_info.json"))
    if not info or not os.path.exists(os.path.join(atl, "sample_map.csv")):
        return False
    return len(glob.glob(os.path.join(atl, "pseudobulk", "group*_profiles.csv"))) == info.get("groups", -1)


def effects_complete(out):
    info = read_json(os.path.join(out, "atlas", "effects", "complete.json")) or {}
    return info.get("version") == A.EFFECTS_VERSION


def stage_version(stage):
    """The method version a stage's stamp must hold: the module's VERSION (build: stream, effects: atlas_core once
    converted; while legacy both use atlas_core.EFFECTS_VERSION, as at e1e107c)."""
    if stage in ("build", "effects") and not common.is_converted(stage):
        return A.EFFECTS_VERSION
    return getattr(importlib.import_module(f"tahoemap.{STAGE_MODULE[stage]}"), "VERSION", 1)


def reference_missing(out, info):
    """Reference sources that did not load on its last run (failed, or skipped offline with no cached file)."""
    src = info.get("sources")
    if not isinstance(src, dict):
        recs = (read_json(os.path.join(out, common.STAGE_DIRS[common.REFERENCE_STAGE], "sources.json")) or {}) \
            .get("sources") or {}
        src = {k: (v or {}).get("status") for k, v in recs.items()}
    return sorted(k for k, s in src.items() if str(s or "").startswith(RETRY_SOURCES))


def stamp_options(st):
    """The options a stamp recorded (2.5 'options'; the e1e107c form info.options)."""
    if isinstance(st.get("options"), dict) and st.get("options"):
        return st["options"]
    return (st.get("info") or {}).get("options") or {}


def stage_state(a, stage, assets=True):
    """'' when the stage's stamp is current for this run, else why the stage must run. Reads only. assets False: the
    explorer's page files (tahoemap/explorer_app) are not compared (explorer_assets_only)."""
    st = read_stamp(a.out, stage)
    if st is None:
        return "not run yet"
    try:
        if st.get("version") != stage_version(stage):
            return "its method changed"
    except ImportError:
        return "its module is missing"
    if st.get("contract") != common.CONTRACT:
        return f"it ran under contract {st.get('contract') or 'before 2.0.0'}; this code is {common.CONTRACT}"
    info = st.get("info") or {}
    ran = stamp_options(st)
    defaults = getattr(a, "defaults", {}) or {}
    for k in result_options().get(stage, ()):
        before = ran.get(k, defaults.get(k))
        if k in getattr(a, "set_options", set()) and getattr(a, k, None) != before:
            return f"{option_text(k, getattr(a, k, None))} now, {option_text(k, before)} when it ran"
    if stage == "build":
        lim = int(info.get("limit_files") or 0)
        if lim != int(getattr(a, "limit_files", 0) or 0):
            return (f"it used only the first {lim} files" if lim else "it used every file") + \
                (f"; now --limit-files {a.limit_files}" if a.limit_files else "")
        n, data = info.get("n_files"), info.get("data")
        if info.get("partial") and n and data:
            now = len(glob.glob(os.path.join(data, "data", "*.parquet")))
            if now > n:
                return f"it was built from {n} files (--allow-partial); {now} are there now"
    if stage == common.REFERENCE_STAGE and not getattr(a, "offline", False):
        if getattr(a, "refresh_reference", False):
            return "--refresh-reference"
        miss = reference_missing(a.out, info)
        if miss:
            return (f"{len(miss)} source(s) did not load last time ({', '.join(miss)}); a run with network retries "
                    "them (--offline keeps the run as it is)")
    if stage == "explorer":
        from . import explorer as X
        if not os.path.isfile(os.path.join(a.out, "explorer", "manifest.json")):
            return "its folder (explorer/) is missing"
        if info.get("run") != X.run_id(a.out):
            return "the stages it was made from changed since it ran"
        if assets and (info.get("assets_sha") or None) != X.assets_sha():
            return EXPLORER_ASSETS
    return ""


EXPLORER_ASSETS = "its page files (tahoemap/explorer_app) changed: only they are copied again"


def explorer_assets_only(a):
    """True when the explorer is current in everything but its page files (tahoemap/explorer_app changed since it
    ran): then only those are copied again (explorer.refresh_assets: seconds, not the whole stage). --redo and
    --from explorer build it whole."""
    if getattr(a, "redo", False) or getattr(a, "start", None) == "explorer" or read_stamp(a.out, "explorer") is None:
        return False
    return stage_state(a, "explorer", assets=False) == "" and stage_state(a, "explorer") == EXPLORER_ASSETS


def active_name(stage, order=None):
    """The stage of the active order a name stands for: comparisons and direction stand for each other while the
    legacy substitution is in force."""
    order = common.active_stages() if order is None else order
    if stage in order or stage is None:
        return stage
    for new, old in common.LEGACY_STAGES.items():
        if stage == new and old in order:
            return old
        if stage == old and new in order:
            return new
    return stage


def plan(a, start=None, stop=None, redo=False, skip=()):
    """(stages to run, why): from the first stage that is missing or out of date (or `start`) to `stop`, in
    common.active_stages() order; every later stage follows; stages in `skip` are left out. Reads only: the status
    command calls it too."""
    order = common.active_stages()
    skip = {active_name(s, order) for s in (skip or ())}
    start, stop = active_name(start, order), active_name(stop, order)
    names = list(order)
    if stop:
        if stop not in names:
            raise SystemExit(f"--to {stop}: not a stage of this run ({' '.join(order)})")
        names = names[:names.index(stop) + 1]
    if start:
        if start not in names:
            raise SystemExit(f"--from {start}: not a stage of this run ({' '.join(order)})")
        return [s for s in names[names.index(start):] if s not in skip], f"--from {start}"
    if redo:
        return [s for s in names if s not in skip], "--redo"
    for i, s in enumerate(names):
        if s in skip:
            continue
        why = stage_state(a, s)
        if why:
            return [x for x in names[i:] if x not in skip], f"{s}: {why}"
    return [], ""


# ----------------------------------------------------------------------------- preflight (2.8)
def _gb(n):
    return f"{(n or 0) / 1e9:,.2f} GB"


def preflight_report(a, stages) -> dict:
    """{"problems": [...], "warnings": [...], "lines": [...]} of the memory and disk plan of `stages`."""
    out = a.out
    dims = common.dims_for_plan(out, getattr(a, "data_in", None) or getattr(a, "data", None))
    probs, warns, lines = [], [], []
    mem = float(getattr(a, "memory_gb", None) or common.memory_gb_default())
    legacy = [s for s in stages if not common.is_converted(s)]
    if legacy:
        lines.append(f"  not estimated (legacy modules): {', '.join(legacy)}")
    for s in stages:
        if s in legacy:
            continue
        n = common.mem_need(s, dims, a)
        if n is None:
            lines.append(f"  {s}: converted, but its module has no need(): not estimated")
            continue
        holds = ", ".join(f"{k} {v:.2f} GB" for k, v in sorted(n.mem_holds.items(), key=lambda kv: -kv[1])[:6])
        lines.append(f"  {s}: memory {n.mem_gb:.2f} GB of {mem:.2f} GB")
        if n.mem_gb > mem:
            probs.append(f"{s} needs {n.mem_gb:.2f} GB of memory, more than --memory-gb {mem:.2f} (holds: {holds})")
    dn = common.disk_need(stages, dims, a)
    free = common.free_disk_bytes(out)
    if dn["stages"]:
        lines.append(f"  disk: peak extra {_gb(dn['peak_bytes'])} (at {dn['peak_stage']}); with the bounds "
                     f"{_gb(dn['peak_bound_bytes'])}; free {_gb(free)}; outputs {_gb(dn['outputs_bytes'])}, "
                     f"temporaries at most {_gb(dn['tmp_peak_bytes'])}")
        if dn["peak_bytes"] > free:
            probs.append(f"the run needs {_gb(dn['peak_bytes'])} of extra disk at its peak (stage "
                         f"{dn['peak_stage']}; outputs {_gb(dn['outputs_bytes'])}, temporaries "
                         f"{_gb(dn['tmp_peak_bytes'])}); {_gb(free)} are free under {out}")
        elif dn["peak_bound_bytes"] > free:
            bounded = sorted({k for n in dn["stages"].values() for k in n.disk_bound})
            warns.append(f"free disk {_gb(free)} lies between the estimated peak {_gb(dn['peak_bytes'])} and the "
                         f"peak with the upper bounds {_gb(dn['peak_bound_bytes'])}; files with a bound: "
                         + ", ".join(bounded[:10]))
        if dn["cache_bytes"] and not dn["cache_in_out"]:
            cfree = common.free_disk_bytes(common.cache_folder(a))
            if dn["cache_bytes"] > cfree:
                probs.append(f"the reference cache needs {_gb(dn['cache_bytes'])}; {_gb(cfree)} are free under "
                             f"{common.cache_folder(a)}")
    return {"problems": probs, "warnings": warns, "lines": lines, "disk": dn}


def preflight(a, stages: list) -> list:
    """Problems that stop the run before any stage starts ([] when it may start): memory per converted stage
    against --memory-gb, the disk peak against the free disk (2.8)."""
    return preflight_report(a, stages)["problems"]


# ----------------------------------------------------------------------------- the reused build
def _link_dir(target, link):
    """A link to a folder: a symlink; on Windows without symlink rights a junction; else a copy. Returns how."""
    try:
        os.symlink(target, link, target_is_directory=True)
        return "symlink"
    except OSError as e:
        err = e
    if os.name == "nt":
        r = subprocess.run(["cmd", "/c", "mklink", "/J", link, target], capture_output=True, text=True)
        if r.returncode == 0 and os.path.isdir(link):
            return "junction"
    log(f"  could not link {target} ({err}); copying it instead (~17 GB on the full data) ...")
    tmp = link + ".part"
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(target, tmp)
    os.replace(tmp, link)
    return "copy"


def reuse_atlas(src, out):
    """Use an old tahoe_atlas.py build (same format): link its pseudobulk, copy its build files."""
    src = os.path.abspath(os.path.expanduser(src))
    if not os.path.exists(os.path.join(src, "build_info.json")):
        sys.exit(f"--reuse-atlas: {src} holds no build_info.json")
    atl = os.path.join(out, "atlas")
    if os.path.isdir(atl) and os.path.samefile(src, atl):
        log(f"Reusing the build in {src} (this output's own atlas folder)")
        return
    os.makedirs(atl, exist_ok=True)
    pb, target = os.path.join(atl, "pseudobulk"), os.path.join(src, "pseudobulk")
    rec = read_json(os.path.join(atl, REUSED)) or {}
    if os.path.isdir(pb) and not is_link(pb) and not os.listdir(pb):
        os.rmdir(pb)                                          # an empty folder left by a build that never started
    if os.path.lexists(pb):
        if not (os.path.realpath(pb) == os.path.realpath(target) or rec.get("source") == src):
            sys.exit(f"--reuse-atlas: {pb} already holds a build that is not the one in {src}. Nothing was changed: "
                     "use a new, empty --out (or delete that pseudobulk folder) to reuse the old build.")
        how = rec.get("how", "symlink")
    else:
        how = _link_dir(target, pb)
        write_json({"source": src, "how": how}, os.path.join(atl, REUSED))
    for f in ("build_info.json", "sample_map.csv", "well_position_check.csv"):
        if os.path.exists(os.path.join(src, f)):
            shutil.copy2(os.path.join(src, f), os.path.join(atl, f))
    log(f"Reusing the build in {src} (its pseudobulk is " + ("copied)" if how == "copy" else f"linked: {how})"))


def adopt_reused(a):
    """Right after reuse_atlas: stamp the reused build as done (the build only; effects runs in this output)."""
    if read_stamp(a.out, "build") is None:
        if not build_complete(a.out):
            sys.exit(f"--reuse-atlas: {a.reuse_atlas} is not a complete build (its build_info.json, sample_map.csv "
                     "and plate groups do not match)")
        info = read_json(os.path.join(a.out, "atlas", "build_info.json")) or {}
        stamp_stage(a.out, "build", stage_version("build"), {**info, "adopted": a.reuse_atlas},
                    options=stage_options(a, "build"))


def check_metadata(a):
    """The effects stage needs Tahoe's gene metadata: say where it is missing before starting."""
    idx = T.discover(a.data_in, os.path.join(a.out, "atlas"))
    if not idx.get("gene"):
        sys.exit(f"Tahoe's gene metadata (metadata/gene_metadata.parquet) is not under {a.data_in}: give --data "
                 "with the Tahoe-100M folder that holds metadata/, or add --stream to fetch the metadata tables")


def tidy_atlas(out):
    """The ported atlas code makes angles/ and reports/ folders: remove them while empty."""
    for d in ("angles", "reports"):
        p = os.path.join(out, "atlas", d)
        try:
            if os.path.isdir(p) and not os.listdir(p):
                os.rmdir(p)
        except OSError:
            pass


# ----------------------------------------------------------------------------- running a stage
def stage_options(a, stage):
    """{dest: value in force} of every RESULT and RECORDED option of the stage (the stamp's options)."""
    dests = result_options().get(stage, ()) + recorded_options().get(stage, ())
    return {k: getattr(a, k, None) for k in dict.fromkeys(dests)}


def _vehicle_for_stamp(a, stage, info):
    """The vehicle record of the run (2.5): None for build; the record the stage returned; else the effects
    stamp's; else computed from atlas/effects/keys/drugs.parquet when it exists."""
    if stage == "build":
        return None
    v = info.pop("vehicle", None) if isinstance(info.get("vehicle"), dict) else None
    if v is not None:
        return v
    st = read_stamp(a.out, "effects") or {}
    if isinstance(st.get("vehicle"), dict):
        return st["vehicle"]
    from . import keys
    try:
        drugs = keys.read(a.out, "drug", ["drug"])
        return common.vehicle_record(drugs["drug"].astype(str).tolist(), common.vehicle_rule(getattr(a, "vehicle",
                                                                                                     None)))
    except (keys.KeysMissing, common.VehicleError, KeyError, ValueError, OSError):
        return None


def legacy_vehicle_record(out):
    """The vehicle record of a legacy effects run: the rule that module applies (labels starting with 'DMSO') over
    the drug labels of atlas/sample_map.csv; None when the file or a match is missing."""
    import pandas as pd
    try:
        labels = pd.read_csv(os.path.join(out, "atlas", "sample_map.csv"), usecols=["drug"])["drug"]
        return common.vehicle_record(sorted(set(labels.dropna().astype(str))), common.vehicle_rule(None))
    except (OSError, ValueError, KeyError, common.VehicleError):
        return None


def record_options(a, stage, minutes=None):
    """Add this run's options (and the vehicle record) to the stamp a legacy stage's run() wrote."""
    st = read_stamp(a.out, stage)
    if st is not None:
        info = dict(st.get("info") or {})
        info.pop("options", None)
        stamp_stage(a.out, stage, st.get("version"), info, options=stage_options(a, stage),
                    vehicle=_vehicle_for_stamp(a, stage, info), minutes=minutes)


def run_stage(stage, a):
    """Run one stage. On Windows a file of the output that another program has open cannot be replaced
    (common.FileInUse, or a PermissionError from the ported atlas code's own writes): the stage stops with a message
    naming the file and the programs that may hold it, not a traceback."""
    if os.name != "nt":
        return _run_stage(stage, a)
    try:
        return _run_stage(stage, a)
    except PermissionError as e:
        msg = str(e) if getattr(e, "path", None) else in_use_text(getattr(e, "filename", None) or "a file of the "
                                                                  "output", f"{type(e).__name__}: {e}", "write")
        sys.exit(f"{stage}: {msg}")


def remove_built_plates(atl):
    """--redo: the build sums every plate again. The build keeps a plate whose files exist while the plate's list of
    input files is unchanged (atlas_core._build_group, verbatim: that is how a stopped build resumes), so data files
    replaced under the same names would keep the old sums. A redo therefore removes the finished plates
    (atlas/pseudobulk/group*) first; a run without --redo resumes as before."""
    pb = os.path.join(atl, "pseudobulk")
    files = sorted(f for f in glob.glob(os.path.join(pb, "group*")) if os.path.isfile(f))
    for f in files:
        remove_file(f)
    n = len({os.path.basename(f).split("_")[0].split(".")[0] for f in files})
    if files:
        log(f"  --redo: removed the {n} finished plate(s) of an earlier build from {pb} ({len(files)} files); every "
            "plate is summed again")
    return len(files)


def _when_met(a, when):
    if not when:
        return True
    neg = when.startswith("!")
    v = bool(getattr(a, when.lstrip("!"), None))
    return not v if neg else v


def missing_inputs(a, stage) -> list:
    """Required files of converted input stages (STAGE_READS) that are absent: [(rel, input stage)]."""
    res = []
    for r in common.STAGE_READS.get(stage, ()):
        r = active_name(r)
        if not common.is_converted(r):
            continue
        for s in schema.specs_for_stage(r):
            if not s.required or any(c in s.path for c in "*{") or not _when_met(a, s.when):
                continue
            if not os.path.exists(os.path.join(a.out, *s.path.split("/"))):
                res.append((s.path, r))
    return res


def clean_before(a, stage) -> list:
    """Removes the previous outputs of a converted stage (2.8) and returns [{"path", "bytes"}] of the removed files
    no FileSpec matches (the stamp's info.removed_unmatched)."""
    cl = common.stage_cleanup(a.out, stage, a)
    for rel, _b in cl["remove"] + cl["unmatched"]:
        remove_file(os.path.join(a.out, *rel.split("/")))
    if cl["remove"] or cl["unmatched"]:
        log(f"  {stage}: removed {len(cl['remove'])} file(s) of its earlier run and {len(cl['unmatched'])} file(s) "
            "of its folder that no FileSpec declares")
    return [{"path": r, "bytes": int(b)} for r, b in cl["unmatched"]]


def _legacy_call(fn, *args, **kw):
    """A legacy stage or look-up call with RuntimeWarning silenced for its duration only (as e1e107c did for the
    whole process; converted stages silence warnings at their call sites)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return fn(*args, **kw)


def _run_converted(stage, a, t0):
    from . import flags
    mod = common.stage_module(stage)
    flags.configure(a)
    miss = [(f, s) for f, s in missing_inputs(a, stage)]
    if miss:
        skipped = set(getattr(a, "skip_list", ()) or ())
        f, s = miss[0]
        why = f" (stage {s} was skipped with --skip)" if s in skipped else f" (stage {s} has not written it)"
        sys.exit(f"{stage}: its input {f} is missing{why}")
    clear_stamps_from(a.out, stage)
    removed = clean_before(a, stage)
    info = mod.run_stage(a.out, a)
    info = dict(info or {})
    if removed:
        info["removed_unmatched"] = removed
    if getattr(a, "skip_list", None):
        info["skipped"] = list(a.skip_list)
    vehicle = _vehicle_for_stamp(a, stage, info)
    stamp_stage(a.out, stage, mod.VERSION, info, options=stage_options(a, stage), vehicle=vehicle,
                minutes=(time.time() - t0) / 60)
    log(f"  stage {stage} finished in {(time.time() - t0) / 60:.1f} min")


def _run_stage(stage, a):
    t0 = time.time()
    atl = os.path.join(a.out, "atlas")
    if stage == "explorer" and explorer_assets_only(a):
        from . import explorer as X
        log("  explorer: only its page files (tahoemap/explorer_app) changed since it ran; copying them again "
            "(--redo builds the whole explorer)")
        X.refresh_assets(a.out)
        log(f"  stage explorer finished in {(time.time() - t0) / 60:.1f} min (page files only)")
        return
    if stage == "build":
        rec = read_json(os.path.join(atl, REUSED)) or {}
        if rec.get("how") in ("symlink", "junction") or is_link(os.path.join(atl, "pseudobulk")):
            sys.exit(f"build: this output's build is linked from {rec.get('source', 'an old atlas')} (--reuse-atlas) "
                     "and is not rebuilt here, so that folder stays as it is. Run from effects (--from effects), or "
                     "use a new --out to build from the data.")
    if common.is_converted(stage):
        return _run_converted(stage, a, t0)
    clear_stamps_from(a.out, stage)
    if stage == "build":
        for f in ("build_info.json", "sample_map.csv", os.path.join("effects", "complete.json"), REUSED):
            try:                                                 # not complete until this build writes them again
                os.remove(os.path.join(atl, f))
            except FileNotFoundError:
                pass
        if getattr(a, "redo", False):
            remove_built_plates(atl)
        if getattr(a, "stream", False):
            _legacy_call(stream.build, atlas_args(a), a.data_in)
        else:
            _legacy_call(stream.build_local, atlas_args(a))
        info = read_json(os.path.join(atl, "build_info.json")) or {}
        stamp_stage(a.out, "build", A.EFFECTS_VERSION, info, options=stage_options(a, "build"), vehicle=None,
                    minutes=(time.time() - t0) / 60)
        tidy_atlas(a.out)
        return
    if stage == "effects":
        if getattr(a, "vehicle", None):
            log("  effects: --vehicle is applied by the converted effects stage (package core); this effects module "
                "uses its own rule, labels starting with 'DMSO', and the stamp records that rule")
        _legacy_call(A.cmd_effects, atlas_args(a))
        info = read_json(os.path.join(atl, "effects", "info.json")) or {}
        stamp_stage(a.out, "effects", A.EFFECTS_VERSION, info, options=stage_options(a, "effects"),
                    vehicle=legacy_vehicle_record(a.out), minutes=(time.time() - t0) / 60)
        tidy_atlas(a.out)
        return
    mod = importlib.import_module(f"tahoemap.{STAGE_MODULE[stage]}")
    kw = {}
    if stage == "tensor":
        kw = {"dtype": a.tensor_dtype, "keep_well": not a.no_well_tensor}
    elif stage == "embed":
        kw = {"dims": a.dims, "min_active": a.min_active, "min_responsive": a.min_responsive}
    elif stage == "direction":
        # the cell lines' genetics: the Tahoe metadata under the data folder (a streamed build's OUT/hf too), else
        # the files atlas/file_index.json lists
        kw = {"data": a.data_in}
    elif stage == "validate":
        # site_url: the explorer's address that report section 4 links to (None: the GitHub Pages address of this
        # code, links.py; '' / 'none': the run folder's own explorer)
        kw = {"site_url": a.site_url}
        if getattr(a, "truth", None):
            kw["truth"] = a.truth
    elif stage in ("vault", "map"):
        kw = {"site_url": a.site_url}                 # None: the GitHub Pages address of this code (links.py)
    elif stage == "explorer":
        from . import links
        kw = {"site_url": links.site_url(a.site_url), "data_url": links.data_url(a.data_url), "line_dd": a.line_dd,
              "pooled_r": a.pooled_r,
              "pages_max_mb": a.pages_max_mb if a.pages_max_mb is not None else getattr(mod, "PAGES_MAX_MB",
                                                                                        PAGES_MAX_MB)}
    elif stage == common.REFERENCE_STAGE:
        kw = {"offline": a.offline, "refresh": a.refresh_reference and not a.offline}
        if a.reference_cache:
            kw["cache_dir"] = a.reference_cache
    _legacy_call(mod.run, a.out, **kw)
    record_options(a, stage, minutes=(time.time() - t0) / 60)
    log(f"  stage {stage} finished in {(time.time() - t0) / 60:.1f} min")


# ----------------------------------------------------------------------------- status
def _tree_bytes(p):
    if os.path.isfile(p):
        return os.path.getsize(p)
    n = 0
    for dp, _dirs, files in os.walk(p):
        for f in files:
            try:
                n += os.path.getsize(os.path.join(dp, f))
            except OSError:
                pass
    return n


def leftover_folders(out) -> list:
    """[(top-level entry, bytes)] of OUT that no active stage folder, contract file or FileSpec covers (for example
    the direction/ or review/ folders of an earlier version)."""
    if not os.path.isdir(out):
        return []
    keep = {common.STAGE_DIRS[s].split("/")[0] for s in common.active_stages()} | {"stages", "hf"}
    for s in schema.load().specs:
        top = s.path.split("/")[0]
        if not any(c in top for c in "*{") and ("/" in s.path or "." in top):
            keep.add(top)
    cache = common.cache_folder(argparse.Namespace(out=out, reference_cache=None))
    keep.add(os.path.relpath(cache, out).split(os.sep)[0])
    res = []
    for name in sorted(os.listdir(out)):
        if name in keep or name.endswith((".tmp", ".part")):
            continue
        p = os.path.join(out, name)
        if os.path.isfile(p) and any(schema.path_regex(s.path).match(name) for s in schema.load().specs):
            continue
        res.append((name, _tree_bytes(p)))
    return res


def cmd_status(a):
    print(f"tahoemap {__version__} (contract {common.CONTRACT})   data: {a.data_in}   output: {a.out}")
    for note in common.legacy_substitutions():
        print(f"  legacy: {note}")
    order = common.active_stages()
    for s in order:
        st = read_stamp(a.out, s)
        try:
            why = stage_state(a, s)
        except Exception as e:  # noqa: BLE001 - status reports, it never stops
            why = f"cannot tell: {e}"
        mark = "done" if not why else ("out of date" if st else "not run")
        when = st.get("finished", "") if st else ""
        ver = f"v{st.get('version')} contract {st.get('contract') or '-'}" if st else ""
        print(f"  {s:<11} {mark:<12} {when:<20} {ver}" + (f"  ({why})" if why and st else ""))
        if st:
            opts = stamp_options(st)
            if opts:
                print("      options: " + ", ".join(f"{k}={v!r}" for k, v in sorted(opts.items())))
            b = (st.get("inputs") or {}).get("build") or {}
            rec = {k: b[k] for k in common.BUILD_RECORD_KEYS if k in b}
            if rec:
                print("      build: " + ", ".join(f"{k}={v!r}" for k, v in rec.items()))
            if common.is_converted(s):
                cl = common.stage_cleanup(a.out, s, a)
                if cl["unmatched"]:
                    print(f"      {len(cl['unmatched'])} file(s) of {common.STAGE_DIRS[s]}/ no FileSpec declares "
                          f"({_gb(cl['unmatched_bytes'])})")
    for ln in explorer_status(a.out):
        print(ln)
    for name, b in leftover_folders(a.out):
        print(f"  left from an earlier version: {name} ({_gb(b)})")
    nxt, why = plan(a, skip=getattr(a, "skip_list", ()))
    if nxt:
        rep = preflight_report(a, nxt)
        print("preflight of what remains:")
        for ln in rep["lines"]:
            print(ln)
        for w in rep["warnings"]:
            print(f"  warning: {w}")
        for p in rep["problems"]:
            print(f"  would stop: {p}")
    print("next: " + (" -> ".join(nxt) + f"   ({why})" if nxt else "nothing; everything is up to date"))


def _mb(n):
    return f"{(n or 0) / 1e6:,.1f} MB"


def explorer_status(out):
    """What the explorer stage recorded (status): bytes and files per volume, its row-count checks (every row of each
    source table in each of its views), the exact check against tables/drug_effects, the self-check, the size
    guard's moves, its warnings, and where to open it. [] when it has not run."""
    st = read_stamp(out, "explorer")
    if not st:
        return []
    i = st.get("info") or {}
    vols = i.get("volumes") or {}
    L = ["explorer: " + "; ".join(f"{n} {_mb(v.get('bytes'))} in {v.get('files', 0):,} files" for n, v in vols.items())]
    comp = i.get("complete") or {}
    short = [f"{src} -> {view}: {got:,} of {want:,} rows" for src, r in sorted(comp.items())
             for view, (want, got) in sorted((r.get("views") or {}).items()) if want != got]
    n_views = sum(len(r.get("views") or {}) for r in comp.values())
    L.append(f"  rows: {len(comp)} source tables, shown in {n_views} places; " +
             ("each place holds every row of its table" if not short else
              f"{len(short)} place(s) miss rows: " + "; ".join(short[:5])))
    ch = i.get("checks") or {}
    de = ch.get("drug_effects") or {}
    if de:
        diff = sum(int(v or 0) for v in (de.get("different") or {}).values())
        L.append(f"  tables/drug_effects: {int(de.get('rows') or 0):,} rows compared with the explorer's values, "
                 f"{diff} difference(s)")
    sc = ch.get("self_check") or {}
    if sc:
        L.append(f"  self-check: {int(sc.get('files') or 0):,} of {int(sc.get('of') or 0):,} files decoded and "
                 f"compared with the sources, {int(sc.get('n_problems') or 0)} difference(s)")
    moves = i.get("moves") or []
    web0 = i.get("web_bytes_before_moves")
    lim = i.get("pages_max_mb")
    L.append("  size guard: " + ("no part moved" if not moves else "moved to the data volume (nothing dropped): "
                                    + "; ".join(f"{m.get('what', m.get('part'))} ({m.get('files', 0):,} files, "
                                                f"{_mb(m.get('bytes_freed'))})" for m in moves))
             + (f" (the pages held {_mb(web0)} before any move; the limit is {lim:g} MiB)"
                if web0 is not None and lim else ""))
    for w in (i.get("warnings") or [])[:5]:
        L.append(f"  warning: {w}")
    L.append(f"  open: {os.path.join(out, 'explorer', 'web', 'index.html')}"
             + (f"   (its address once published: {i['site_url']})" if i.get("site_url") else ""))
    return L


# ----------------------------------------------------------------------------- duplicate
# duplicate: in the numeric stage folders the arrays and tables are written once (to a .tmp file, then swapped in),
# so a hard link shares them safely: a stage that runs again in either copy replaces the file instead of writing into
# it. (On Windows a file in use cannot be replaced, and the two names are one file: not while the other copy has it
# open.)
HARDLINK_EXT = (".npy", ".npz", ".parquet")
DUPLICATED = "duplicated_from.json"


def hardlink_dirs() -> tuple:
    """The top folders of the numeric stages in common.active_stages() (direction/ while it runs in the place of
    comparisons, comparisons/ after)."""
    numeric = set(common.NUMERIC_STAGES) | set(common.LEGACY_STAGES.values())
    return tuple(dict.fromkeys(common.STAGE_DIRS[s].split("/")[0] for s in common.active_stages() if s in numeric))


def _git(repo, *args):
    """stdout of `git -C repo ARGS`, or None (git not found - common.find_git -, or it failed)."""
    return git_out(find_git(), repo, *args)


def _inside(a, b, P=os.path):
    """a is b or lies inside b, compared as the file system does (case-insensitive on Windows; links and junctions
    resolved). P: the path module (ntpath in the tests)."""
    for f in (P.abspath, P.realpath):
        x, y = P.normcase(f(a)), P.normcase(f(b))
        if x == y or x.startswith(y.rstrip(P.sep) + P.sep):
            return True
    return False


def _keep_dir_link(sp, dp):
    """A link to a folder found by duplicate: a symbolic link is made again with its own target (relative ones
    stay relative); a junction (Windows: os.path.islink is False for one), or a symlink this account may not make,
    with _link_dir - a symlink, else a junction, else (the last resort) a copy. Returns how."""
    tgt = os.readlink(sp)
    if os.path.islink(sp):
        try:
            os.symlink(tgt, dp, target_is_directory=True)
            return "symlink"
        except OSError:
            pass
    if tgt.startswith("\\\\?\\") and not tgt.startswith("\\\\?\\UNC\\"):
        tgt = tgt[4:]                                   # (a junction's target as os.readlink gives it: \\?\C:\...)
    return _link_dir(os.path.join(os.path.dirname(sp), tgt), dp)


def duplicate(src, dest, repo=None):
    """Copy the output folder `src` to `dest`: large immutable arrays hard-linked when on the same file system (else
    copied), everything else copied, symbolic links kept as links; temporary and job files left out. Writes
    dest/duplicated_from.json. With `repo`, also `git clone`s this code repository there. Returns the record."""
    src, dest = os.path.abspath(src), os.path.abspath(dest)
    if not os.path.isdir(os.path.join(src, "stages")):
        sys.exit(f"duplicate: {src} is not a tahoemap output folder (no stages/); give --out with one")
    if os.path.exists(dest) and (not os.path.isdir(dest) or os.listdir(dest)):
        sys.exit(f"duplicate: {dest} exists and is not empty; give a new folder")
    if _inside(dest, src) or _inside(src, dest):
        sys.exit("duplicate: the destination must lie outside the output folder (and not contain it)")
    code_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    git = find_git()
    if repo:
        repo = os.path.abspath(os.path.expanduser(repo))
        if os.path.exists(repo) and os.listdir(repo):
            sys.exit(f"duplicate --repo: {repo} exists and is not empty; give a new folder")
        if git is None:
            sys.exit(f"duplicate --repo: {GIT_MISSING}")
        if git_out(git, code_root, "rev-parse", "--show-toplevel") is None:
            sys.exit(f"duplicate --repo: {code_root} is not a git repository (or {git} could not be run)")
    os.makedirs(dest, exist_ok=True)
    links = hardlink_dirs()
    n = {"hard_linked": 0, "copied": 0, "symlinks": 0, "skipped": 0}
    size = {"hard_linked": 0, "copied": 0}
    t0 = time.time()
    log(f"Duplicating {src} -> {dest} ...")
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        top = rel.split(os.sep)[0] if rel != "." else ""
        droot = os.path.join(dest, rel) if rel != "." else dest
        os.makedirs(droot, exist_ok=True)
        for d in list(dirs):
            sp = os.path.join(root, d)
            if is_link(sp):                        # e.g. atlas/pseudobulk of a --reuse-atlas output: keep the link
                if _keep_dir_link(sp, os.path.join(droot, d)) != "copy":     # (a symlink or a junction)
                    n["symlinks"] += 1
                dirs.remove(d)
        for f in files:
            sp, dp = os.path.join(root, f), os.path.join(droot, f)
            if f.endswith((".tmp", ".part")) or f in (JOB_PID, common.PIPELINE_LOCK) \
                    or (rel == "." and f == DUPLICATED):
                n["skipped"] += 1
                continue
            if os.path.islink(sp):
                os.symlink(os.readlink(sp), dp)
                n["symlinks"] += 1
                continue
            if top in links and f.endswith(HARDLINK_EXT):
                try:
                    os.link(sp, dp)
                    n["hard_linked"] += 1
                    size["hard_linked"] += os.path.getsize(sp)
                    continue
                except OSError:                    # another file system, or links not allowed: copy
                    pass
            shutil.copy2(sp, dp)
            n["copied"] += 1
            size["copied"] += os.path.getsize(sp)
    stamps = {s: read_stamp(src, s) for s in ALL_STAGES}
    status = git_out(git, code_root, "status", "--porcelain")
    rec = {"source": src, "destination": dest, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
           "code": {"version": __version__, "repository": code_root,
                    "commit": git_out(git, code_root, "rev-parse", "HEAD"),
                    "branch": git_out(git, code_root, "rev-parse", "--abbrev-ref", "HEAD"),
                    "uncommitted_changes": None if status is None else bool(status),     # None: unknown (no git)
                    "remote": git_out(git, code_root, "remote", "get-url", "origin")},
           "stages": {s: v for s, v in stamps.items() if v}, "files": n,
           "bytes": size, "hard_linked": f"*{', *'.join(HARDLINK_EXT)} under {', '.join(links)} "
                                         "(when on the same file system)", "repo_clone": None}
    if repo:
        if rec["code"]["uncommitted_changes"]:
            log("  note: the code repository has uncommitted changes; the clone gets only what is committed")
        try:
            r = subprocess.run([git, "clone", "--quiet", code_root, repo], capture_output=True, encoding="utf-8",
                               errors="replace")
            err = r.stderr.strip()[:500] if r.returncode != 0 else ""
        except OSError as e:
            err = f"{git} could not be run: {e}"
        if err:
            log(f"  git clone failed: {err}")
        else:
            rec["repo_clone"] = {"path": repo, "commit": git_out(git, repo, "rev-parse", "HEAD"),
                                 "branch": git_out(git, repo, "rev-parse", "--abbrev-ref", "HEAD")}
            log(f"  code cloned to {repo} (branch {rec['repo_clone']['branch']}, its origin is {code_root})")
    if git is None:
        log(f"  note: {GIT_MISSING}; {DUPLICATED} records no commit")
    write_json(rec, os.path.join(dest, DUPLICATED))
    log(f"Duplicated in {time.time() - t0:.0f} s: {n['hard_linked']:,} files hard-linked "
        f"({size['hard_linked'] / 1e9:.2f} GB shared), {n['copied']:,} copied ({size['copied'] / 1e9:.2f} GB), "
        f"{n['symlinks']} links kept, {n['skipped']} temporary files left out. Use --out {dest} for the copy.")
    return rec


def cmd_duplicate(a):
    if len(a.names or []) != 1:
        sys.exit("usage: python -m tahoemap duplicate DEST [--out SOURCE_OUTPUT] [--repo DIR]")
    return duplicate(a.out, os.path.expanduser(a.names[0]), a.repo)


def cmd_dossier(a):
    if not common.module_exists("surfaces"):
        sys.exit("dossier: surfaces module not available (it comes with the surfaces-base package)")
    surfaces = importlib.import_module("tahoemap.surfaces")   # a module of a later package (surfaces-base)
    return surfaces.main(a)


def cmd_part(a):
    """A command declared in a schema part (Command record): its function(a)."""
    c = part_commands()[a.command]
    fn = getattr(importlib.import_module(c.module), c.function)
    if not c.writes:
        return fn(a)
    mark_output(a.out)
    lock = PipelineLock(a.out, "tahoemap " + a.command)
    ok, who = lock.acquire()
    if not ok:
        sys.exit(f"Another tahoemap command is working on {a.out} ({who}; lock file {lock.path})")
    try:
        return fn(a)
    finally:
        lock.release()


def _drop_pid_file(path, pid):
    try:
        with open(path, encoding="utf-8") as fh:
            mine = fh.read().strip() == str(pid)
        if mine:
            os.remove(path)
    except OSError:
        pass


def job_setup(out):
    """A background job of the `tahoe` wrapper leads its own process group (so `tahoe stop` reaches its workers and
    downloads too); every pipeline command removes the wrapper's pid file when it ends, if the file names it."""
    if os.environ.pop(JOB_ENV, None) and hasattr(os, "setpgrp") and os.getpgrp() != os.getpid():
        try:
            os.setpgrp()
        except OSError:
            pass
    atexit.register(_drop_pid_file, os.path.join(out, JOB_PID), os.getpid())


def _skip_list(a):
    if not getattr(a, "skip", None):
        return ()
    names = [s.strip() for s in str(a.skip).split(",") if s.strip()]
    bad = [s for s in names if s not in ALL_STAGES]
    if bad:
        sys.exit(f"--skip: {', '.join(bad)} is not a stage ({' '.join(ALL_STAGES)})")
    return tuple(dict.fromkeys(names))


def main(argv=None):
    ap = make_parser()
    a = ap.parse_args(argv)
    order = common.active_stages()
    start, stop = active_name(a.start, order), active_name(a.stop, order)
    if start and stop and start in order and stop in order and order.index(start) > order.index(stop):
        sys.exit(f"--from {a.start} comes after --to {a.stop}: nothing to run (the stages in order: "
                 f"{' '.join(order)})")
    if a.reuse_atlas and (a.command == "build" or "build" in (a.start, a.stop)):
        sys.exit("--reuse-atlas reuses the build: it does not go with the build command or with --from / --to build")
    a.skip_list = _skip_list(a)
    if a.memory_gb is None:
        a.memory_gb = round(common.memory_gb_default(), 2)
    try:
        common.vehicle_rule(a.vehicle)
    except common.VehicleError as e:
        sys.exit(f"--vehicle: {e}")
    a.defaults = {k: ap.get_default(k) for k in remembered()}
    a.data = os.path.abspath(os.path.expanduser(a.data)) if a.data else default_data()
    a.out = os.path.abspath(os.path.expanduser(a.out)) if a.out else os.path.join(a.data, "tahoemap")
    if a.layout:
        a.layout = os.path.abspath(os.path.expanduser(a.layout))
    computes = a.command == "run" or a.command in ALL_STAGES
    earlier = remember_options(a, given_options(argv), save=computes)
    notes = [f"Options given to an earlier run on this output: {', '.join(earlier)} (give one to change it)"] \
        if earlier else []
    hf = os.path.join(a.out, "hf")
    if not a.stream and a.command in ("run", "build") and os.path.exists(os.path.join(hf, stream.FILE_PLATES)) \
            and not glob.glob(os.path.join(a.data, "data", "*.parquet")) and not a.reuse_atlas \
            and (a.command == "build" or stage_state(a, "build")):
        a.stream = True                       # never index the files in flight as if they were the whole data
        notes.append("This output's build was started with --stream and is not finished: it continues streaming "
                     "(as with --stream)")
    if a.stream:
        a.data_in = hf
        os.makedirs(hf, exist_ok=True)
    elif os.path.isdir(os.path.join(hf, "metadata")) and not os.path.isdir(os.path.join(a.data, "metadata")):
        a.data_in = hf                                          # a streamed build: keep using its metadata
    else:
        a.data_in = a.data
    if a.data_in == a.data and not os.path.isdir(a.data) and a.command in ("run", "build"):
        sys.exit(f"No data folder {a.data}: download Tahoe-100M there (tahoe download), give --data, or use "
                 "--stream to read it from Hugging Face" + (" (with --reuse-atlas it fetches the metadata tables)"
                                                            if a.reuse_atlas else ""))
    T.safe_console()
    if a.command in LOOKUPS:
        from . import query
        global LOOKUP_DONE
        # a converted look-up sets no warning filter of its own (R12: np.errstate at the computations; request
        # lookups--4); the e1e107c look-ups ran with RuntimeWarning silenced
        rc = query.main(a) if common.is_converted(query) else _legacy_call(query.main, a)
        LOOKUP_DONE = True
        return rc
    if a.command == "status":
        return cmd_status(a)
    if a.command == "dossier":
        return cmd_dossier(a)
    if a.command == "duplicate":
        return cmd_duplicate(a)
    if a.command == "export":
        from . import export
        return export.cli(a)
    if a.command in part_commands() and a.command not in ALL_STAGES:
        return cmd_part(a)
    mark_output(a.out)
    lock = PipelineLock(a.out, "tahoemap " + " ".join(sys.argv[1:] if argv is None else argv))
    ok, who = lock.acquire()
    if not ok:                                  # two commands computing on one output would overwrite each other
        sys.exit(f"Another tahoemap command is working on {a.out} ({who}; lock file {lock.path}). Wait for it to "
                 "finish, or stop it first. If you are sure that nothing runs there, delete that file.")
    job_setup(a.out)
    T.start_run_log(os.path.join(a.out, "run.log"), "tahoemap " + " ".join(sys.argv[1:] if argv is None else argv))
    try:
        with T.keep_awake(f"tahoemap {a.command}"):
            for n in notes:
                log(n)
            skip = tuple(a.skip_list)
            if a.reuse_atlas:
                if a.stream:
                    stream.fetch_metadata(os.path.join(a.data_in, "metadata"))
                reuse_atlas(a.reuse_atlas, a.out)
                adopt_reused(a)
                skip += ("build",)
            if a.command == "run":
                todo, why = plan(a, a.start, a.stop, a.redo, skip)
                log("Plan: " + (" -> ".join(todo) + f"   ({why})" if todo else
                                "nothing to do; everything is up to date"))
                for note in common.legacy_substitutions():
                    log(f"  legacy: {note}")
            else:
                todo = [active_name(a.command)]
            rep = preflight_report(a, todo)
            for ln in rep["lines"]:
                log(ln)
            for w in rep["warnings"]:
                log(f"  warning: {w}")
            if rep["problems"]:
                sys.exit("Preflight: the run does not start.\n  " + "\n  ".join(rep["problems"]))
            if "effects" in todo and "build" not in todo:
                check_metadata(a)
            t0 = time.time()
            for s in todo:
                if a.command == "run":
                    log(f"===== stage {s} =====")
                run_stage(s, a)
            if a.command == "run":
                xi = os.path.join(a.out, "explorer", "web", "index.html")
                log(f"Run done in {(time.time() - t0) / 60:.1f} min. Vault: {os.path.join(a.out, 'vault')}  "
                    f"map: {os.path.join(a.out, 'map', 'gene_map.html')}"
                    + (f"  explorer: {xi}" if os.path.exists(xi) else ""))
    except SystemExit as e:
        T.log_exit(e)
        raise
    finally:
        lock.release()


if __name__ == "__main__":
    main()
