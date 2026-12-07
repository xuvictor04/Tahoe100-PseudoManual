"""common - shared helpers of the suite (contract 2.0.0): the stage order and output layout, sizes (Dims), the vehicle
rule, chunk sizes with the memory and disk plan (Need), atomic writers and readers checked against the schema, stage
stamps, p and q in log space, list caps, and the names kept for modules that are not converted yet (DEPRECATED)."""

import contextlib
import datetime
import hashlib
import importlib
import importlib.util
import json
import math
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import tlib as T

CONTRACT = "2.0.0"
log = T.log

# ----------------------------------------------------------------------------- stages and output layout (2.1 - 2.3)
# One stamp per finished stage in OUT/stages/<stage>.json. The numeric stages (build .. comparisons) read counts and
# the experimental design only; reference and xref add cross-references after them; validate, vault, map and explorer
# show what the stages above wrote.
STAGES = ["build", "effects", "tensor", "tables", "embed", "relations", "graph", "comparisons", "reference", "xref",
          "validate", "vault", "map", "explorer"]
NUMERIC_STAGES = STAGES[:8]
XREF_STAGES = ["reference", "xref"]
REFERENCE_STAGE, XREF_STAGE = XREF_STAGES
REFERENCE_CACHE = "reference/downloads"      # default --reference-cache, OUT-relative
SURFACE_STAGES = ["validate", "vault", "map", "explorer"]
LEGACY_STAGES = {"comparisons": "direction"}
SWAP_STAGES = ("vault", "map", "explorer")
# the module that computes each stage (cli.STAGE_MODULE is this dict); "direction" is the legacy stage that runs in
# the place of comparisons until tahoemap/comparisons.py exists
STAGE_MODULES = {"build": "stream", "effects": "atlas_core", "tensor": "tensor", "tables": "tables", "embed": "embed",
                 "relations": "relations", "graph": "graph", "comparisons": "comparisons", "reference": "reference",
                 "xref": "xref", "validate": "validate", "vault": "vault", "map": "html_map",
                 "explorer": "explorer", "direction": "direction"}
STAGE_DIRS = {"build": "atlas", "effects": "atlas/effects", "tensor": "tensor", "tables": "tables", "embed": "embed",
              "relations": "relations", "graph": "graph", "comparisons": "comparisons", "reference": "reference",
              "xref": "xref", "validate": "validation", "vault": "vault", "map": "map", "explorer": "explorer",
              "direction": "direction"}
# the stages whose OUT folders each stage may read (2.3); the source tables each may read are in STAGE_SOURCE_READS
STAGE_READS = {
    "build": (),
    "effects": ("build",),
    "tensor": ("build", "effects"),
    "tables": ("build", "effects", "tensor"),
    "embed": ("effects", "tensor", "tables"),
    "relations": ("effects", "tensor", "tables", "embed"),
    "graph": ("effects", "tensor", "tables", "embed", "relations"),
    "comparisons": ("build", "effects", "tensor", "tables", "embed", "relations", "graph"),
    "direction": ("build", "effects", "tensor", "tables", "embed", "relations", "graph"),
    "reference": ("build", "effects"),
    "xref": tuple(NUMERIC_STAGES) + ("reference",),
    "validate": tuple(NUMERIC_STAGES) + ("reference", "xref"),
    "vault": tuple(NUMERIC_STAGES) + ("reference", "xref", "validate"),
    "map": tuple(NUMERIC_STAGES) + ("reference", "xref", "validate", "vault"),
    "explorer": tuple(NUMERIC_STAGES) + ("reference", "xref", "validate", "vault", "map"),
}
STAGE_SOURCE_READS = {
    "build": ("expression parquet files (genes, expressions, sample, cell_line_id, plate, drug, BARCODE_SUB_LIB_ID)",
              "sample metadata (sample, drugname_drugconc, plate, mean_gene_count, mean_tscp_count, mean_pcnt_mito)",
              "gene metadata (token_id, gene_symbol, ensembl_id as labels)", "--layout CSV"),
    "effects": ("gene metadata (labels)", "sample metadata (as build)",
                "cell line metadata Cell_ID_Cellosaur, cell_name, Cell_ID_DepMap (labels only, legacy lines.csv)"),
    "tables": ("cell line metadata cell_name, Cell_ID_DepMap, Cell_ID_Cellosaur (labels only)",),
    "reference": ("gene and drug metadata (every column except the AI-written approval-notes column)",),
    "xref": ("every metadata column except the AI-written approval-notes column", "tahoemap/data/gene_set_lists.json",
             "suite lists with --with-suite-lists", "Tahoe's pseudobulk DE table with --with-tahoe-de"),
    "validate": ("as xref, through xref_registry",),
}
INTERPRETER_GB = 0.08
TEST_CHUNKS_ENV = "TAHOEMAP_TEST_CHUNKS"
VEHICLE_PREFIX = "DMSO"
CITATION = {
    "dataset": "Tahoe-100M (Hugging Face tahoebio/Tahoe-100M)", "licence": "CC0-1.0",
    "url": "https://huggingface.co/datasets/tahoebio/Tahoe-100M",
    "paper": "Zhang J, Ubas AA, de Borja R, Svensson V, Thomas N, Thakar N, Lai I, Winters A, Khan U, Jones MG, et al. "
             "Tahoe-100M: A Giga-Scale Single-Cell Perturbation Atlas for Context-Dependent Gene Function and Cellular "
             "Modeling. bioRxiv 2025. doi:10.1101/2025.02.20.639398",
    "doi": "10.1101/2025.02.20.639398"}
# Words outputs, docstrings, registry texts and FileSpec definitions never hold (A5): case-insensitive regular
# expressions, each matched with word boundaries. One definition, used by every A5 check.
BANNED_WORDS = (r"probabl\w*", r"likely", r"unlikely", r"mechanism\w*", r"clean\w*", r"novel\w*", r"driver\w*",
                r"artifact\w*", r"artefact\w*", r"toxic\w*", r"unreliable", r"trust\w*", r"untrust\w*",
                r"suspicio\w*", r"caveat\w*", r"verdict\w*", r"explain\w*", r"cause[sd]?", r"causal\w*", r"acts on",
                r"upstream", r"downstream", r"activat\w*", r"repress\w*", r"killed", r"healthy", r"real effect",
                r"read with care", r"grade [abc]\b", r"evidence grade", r"strong evidence", r"weak evidence",
                r"confirm\w*", r"proof", r"proves?", r"presum\w*", r"wild[- ]type", r"knock-?out", r"raised by",
                r"lowered by")
BANNED_SIGNS = ("→", "←", "↑", "↓", "⚠")
_BANNED_RE = re.compile(r"(?i)\b(?:" + "|".join(f"(?:{w})" for w in BANNED_WORDS) + r")\b")


def banned_hits(text):
    """[(matched text, position)] of every BANNED_WORDS match and every sign of BANNED_SIGNS in text."""
    s = str(text)
    hits = [(m.group(0), m.start()) for m in _BANNED_RE.finditer(s)]
    hits += [(ch, i) for i, ch in enumerate(s) if ch in BANNED_SIGNS]
    return sorted(hits, key=lambda h: h[1])


# ----------------------------------------------------------------------------- stage helpers (3.1.2)
_CONVERTED_CACHE = {}
_PKG_DIR = os.path.dirname(os.path.abspath(__file__))


def _module_name(x):
    """'tahoemap.<m>' for a stage name, a module name ('tables', 'tahoemap.tables') or a module object."""
    if not isinstance(x, str):
        return getattr(x, "__name__", "")
    if x in STAGE_MODULES:
        x = STAGE_MODULES[x]
    return x if x.startswith("tahoemap.") else "tahoemap." + x


def module_file(name):
    """The .py file of a tahoemap module (by stage or module name), or None when it does not exist."""
    mod = _module_name(name)
    parts = mod.split(".")[1:]
    base = os.path.join(_PKG_DIR, *parts)
    for cand in (base + ".py", os.path.join(base, "__init__.py")):
        if os.path.isfile(cand):
            return cand
    return None


def module_exists(name) -> bool:
    return module_file(name) is not None


def _static_contract(path):
    """The value of a module-level `CONTRACT = "..."` assignment in a Python file (read as a syntax tree), or None."""
    import ast
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = (path, st.st_mtime_ns, st.st_size)
    if key in _CONVERTED_CACHE:
        return _CONVERTED_CACHE[key]
    val = None
    try:
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=path)
        for n in tree.body:
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "CONTRACT" for t in n.targets):
                if isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                    val = n.value.value
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        val = None
    _CONVERTED_CACHE[key] = val
    return val


def is_converted(module) -> bool:
    """True for a converted module: getattr(module, "CONTRACT", None) == CONTRACT. A string (stage name or module
    name) is looked up in the module's source without importing it."""
    if isinstance(module, str):
        f = module_file(module)
        return f is not None and _static_contract(f) == CONTRACT
    return getattr(module, "CONTRACT", None) == CONTRACT


def active_stages() -> list[str]:
    """The order cli runs (2.1): STAGES with the legacy substitutions in force - direction in the place of comparisons
    while tahoemap/comparisons.py does not exist, xref left out while tahoemap/xref.py does not exist, and reference
    right after tensor while a module of a numeric stage in this order is not converted."""
    order = []
    for s in STAGES:
        if s in LEGACY_STAGES and not module_exists(s):
            order.append(LEGACY_STAGES[s])
        elif s == XREF_STAGE and not module_exists(XREF_STAGE):
            continue
        else:
            order.append(s)
    numeric = [s for s in order if s in NUMERIC_STAGES or s in LEGACY_STAGES.values()]
    if REFERENCE_STAGE in order and any(not is_converted(s) for s in numeric):
        order.remove(REFERENCE_STAGE)
        order.insert(order.index("tensor") + 1, REFERENCE_STAGE)
    return order


def legacy_substitutions() -> list[str]:
    """The substitutions of active_stages() in force, as text (status)."""
    notes = []
    for s, old in LEGACY_STAGES.items():
        if not module_exists(s):
            notes.append(f"{old} runs in the place of {s} (tahoemap/{STAGE_MODULES[s]}.py does not exist yet)")
    if not module_exists(XREF_STAGE):
        notes.append(f"{XREF_STAGE} is left out (tahoemap/{XREF_STAGE}.py does not exist yet)")
    order = active_stages()
    if REFERENCE_STAGE in order and "tensor" in order and order.index(REFERENCE_STAGE) == order.index("tensor") + 1:
        notes.append(f"{REFERENCE_STAGE} runs right after tensor (a numeric stage module is not converted yet)")
    return notes


def stage_dir(out: str, stage: str) -> str:
    """os.path.join(out, STAGE_DIRS[stage]), created."""
    d = os.path.join(out, *STAGE_DIRS[stage].split("/"))
    os.makedirs(d, exist_ok=True)
    return d


def clear_stamps_from(out: str, stage: str) -> None:
    """A stage that runs again makes every later stage of active_stages() out of date (direction accepted)."""
    order = active_stages()
    if stage not in order:
        order = STAGES if stage in STAGES else order
    if stage not in order:
        raise ValueError(f"unknown stage {stage}")
    for s in order[order.index(stage):]:
        p = os.path.join(out, "stages", s + ".json")
        if os.path.exists(p):
            os.remove(p)


# ----------------------------------------------------------------------------- dims (3.1.3)
@dataclass(frozen=True)
class Dims:
    G: int      # gene tokens: max(token_id) + 1 of Tahoe's gene metadata (every token, D5)
    N: int      # wells (every well, failed ones included)
    L: int      # lines (every cell_line_id, plus 1 for the no-line-id group when present)
    D: int      # drug-dose rows, vehicle rows included
    DR: int     # drugs, vehicle included
    P: int      # plates
    NP: int     # profiles: (well, line) pairs with >= 1 cell
    VP: int     # (plate, dose) groups
    K: int = 64  # embedding dimensions


REAL_DIMS = Dims(G=62713, N=1344, L=50, D=1132, DR=380, P=14, NP=67200, VP=42, K=64)
DIM_NAMES = ("G", "N", "L", "D", "DR", "P", "NP", "VP", "K")


def dims_of(out: str) -> Dims:
    """atlas/effects/info.json["dims"] (KeyError when absent); K from embed/info.json["k"] when that file exists."""
    info = read_json(os.path.join(out, "atlas", "effects", "info.json")) or {}
    d = dict(info["dims"])
    emb = read_json(os.path.join(out, "embed", "info.json"))
    if isinstance(emb, dict) and emb.get("k") is not None:
        d["K"] = int(emb["k"])
    return Dims(**{k: int(d[k]) for k in DIM_NAMES if k in d})


def _gene_metadata_path(out):
    idx = read_json(os.path.join(out, "atlas", "file_index.json")) or {}
    for key in ("gene", "gene_metadata"):
        p = idx.get(key)
        if isinstance(p, list):
            p = p[0] if p else None
        if isinstance(p, str) and os.path.isfile(p):
            return p
    for cand in (os.path.join(out, "hf", "metadata", "gene_metadata.parquet"),):
        if os.path.isfile(cand):
            return cand
    return None


def _dose_key(conc, unit, plate):
    """The dose part of a drug-dose estimate: the parsed concentration with its unit; a well without a number counts
    once per plate (effects groups such wells by plate)."""
    c = str(conc).strip()
    return f"{c} {str(unit).strip()}".strip() if c and c.lower() != "nan" else f"plate {plate}"


def _dims_from_wells(G, drug, plate, dose, L, NP) -> Dims:
    """Dims from the per-well drug, plate and dose of the build or of the sample metadata (lists of equal length)."""
    n = len(drug)
    return Dims(G=G, N=n, L=L, D=len(set(zip(drug, dose))), DR=len(set(drug)), P=len(set(plate)), NP=NP,
                VP=len(set(zip(plate, dose))))


def dims_from_build(out: str) -> Dims | None:
    """Sizes from the build's files: atlas/sample_map.csv (wells, plates, drugs, drug-doses, plate-dose groups), the
    pseudobulk profile lists (profiles, lines) and the gene metadata (tokens). None when a file is missing. The dose
    of a well is the `dose` or `conc` column when the file has one, else the build's parsed `conc_source` with its
    `unit` (a vehicle with several parsed concentrations counts once per value: an upper bound)."""
    import glob
    sm_p = os.path.join(out, "atlas", "sample_map.csv")
    gm = _gene_metadata_path(out)
    if not os.path.isfile(sm_p) or gm is None:
        return None
    try:
        sm = pd.read_csv(sm_p, dtype=str, keep_default_na=False)
        tok = pd.read_parquet(gm, columns=["token_id"])["token_id"]
        G = int(pd.to_numeric(tok).max()) + 1
        prof = [pd.read_csv(f, dtype=str, keep_default_na=False)
                for f in sorted(glob.glob(os.path.join(out, "atlas", "pseudobulk", "group*_profiles.csv")))]
    except (OSError, ValueError, KeyError):
        return None
    pf = pd.concat(prof, ignore_index=True) if prof else pd.DataFrame()
    line_col = "cell_line_id" if "cell_line_id" in pf else None
    L = int(pf[line_col].nunique()) if line_col else 0
    n = len(sm)
    drug = sm["drug"].tolist() if "drug" in sm else [""] * n
    plate = sm["plate"].tolist() if "plate" in sm else [""] * n
    if "dose" in sm:
        dose = sm["dose"].tolist()
    elif "conc" in sm:
        dose = sm["conc"].tolist()
    elif "conc_source" in sm:
        unit = sm["unit"].tolist() if "unit" in sm else [""] * n
        dose = [_dose_key(c, u, p) for c, u, p in zip(sm["conc_source"].tolist(), unit, plate)]
    else:
        dose = [""] * n
    return _dims_from_wells(G, drug, plate, dose, L, len(pf))


def _data_tables(data: str, out: str | None) -> dict:
    """{index class: [parquet files]} of the metadata in a data folder, without writing anything: the build's own
    index (OUT/atlas/file_index.json) when it was made from this folder, else the tables classified by their columns
    (tlib.classify_columns), first those of <data>/metadata, then, when no gene or sample table is there, every parquet
    file of the folder (the build's discovery, without its cache)."""
    data_abs = os.path.abspath(data)
    if out:
        idx = read_json(os.path.join(out, "atlas", "file_index.json")) or {}
        if isinstance(idx, dict) and isinstance(idx.get("data_dir"), str) \
                and os.path.normcase(os.path.realpath(idx["data_dir"])) == os.path.normcase(os.path.realpath(data_abs)):
            got = {k: [f for f in (idx.get(k) or []) if isinstance(f, str) and os.path.isfile(f)]
                   for k in ("gene", "sample", "cell_line")}
            if got["gene"] and got["sample"]:
                return got
    import glob
    import pyarrow.parquet as pq
    found = {"gene": [], "sample": [], "cell_line": []}
    meta = sorted(glob.glob(os.path.join(data_abs, "metadata", "*.parquet")), key=os.path.normcase)
    for files in (meta, None):
        if files is None:
            if found["gene"] and found["sample"]:
                break
            found = {"gene": [], "sample": [], "cell_line": []}
            files = T.data_parquets(data_abs, out if out else data_abs + ".none")
        for f in files:
            try:
                k = T.classify_columns(pq.read_schema(f).names)
            except Exception:  # noqa: BLE001 - an unreadable file is the build's to report
                continue
            if k in found:
                found[k].append(f)
    return found


def dims_from_data(data: str, out: str | None = None) -> Dims | None:
    """Sizes estimated from Tahoe's metadata in a data folder, before any build (2.8): G = max token_id + 1 of the gene
    metadata, N = sample rows, P plates, DR drugs, D (drug, dose) and VP (plate, dose) with the dose the first
    parsed (conc, unit) of drugname_drugconc, L = distinct cell-line ids of the cell-line metadata + 1 (the group
    without a line id), NP = N x L (an upper bound). None when the folder holds no gene or sample metadata."""
    if not data or not os.path.isdir(data):
        return None
    try:
        tabs = _data_tables(data, out)
        if not tabs["gene"] or not tabs["sample"]:
            return None
        G = 0
        for f in tabs["gene"]:
            tok = pd.to_numeric(pd.read_parquet(f, columns=["token_id"])["token_id"], errors="coerce")
            if tok.notna().any():
                G = max(G, int(tok.max()) + 1)
        import pyarrow.parquet as pq
        smd = []
        for f in tabs["sample"]:
            have = set(pq.read_schema(f).names)
            smd.append(pd.read_parquet(f, columns=[c for c in ("sample", "plate", "drug", "drugname_drugconc")
                                                   if c in have]))
        sm = pd.concat(smd, ignore_index=True).drop_duplicates("sample") if smd else pd.DataFrame()
        lines = set()
        for f in tabs["cell_line"]:
            have = set(pq.read_schema(f).names)
            col = "Cell_ID_Cellosaur" if "Cell_ID_Cellosaur" in have else "cell_name"
            lines |= set(pd.read_parquet(f, columns=[col])[col].dropna().astype(str))
    except (OSError, ValueError, KeyError):
        return None
    n = len(sm)
    if not G or not n:
        return None
    drug = sm["drug"].astype(str).tolist() if "drug" in sm else [""] * n
    plate = sm["plate"].astype(str).tolist() if "plate" in sm else [""] * n
    pairs = [T.parse_conc_pairs(x) if isinstance(x, str) else [] for x in
             (sm["drugname_drugconc"] if "drugname_drugconc" in sm else [None] * n)]
    dose = [_dose_key(f"{p[0][0]:.6g}" if p else "", p[0][1] if p else "", pl) for p, pl in zip(pairs, plate)]
    L = len(lines) + 1
    return _dims_from_wells(G, drug, plate, dose, L, n * L)


def dims_for_plan(out: str, data: str | None = None) -> Dims:
    """2.8: dims_of(out), else dims_from_build(out), else dims_from_data(data) (the metadata of the data folder the
    run reads, before any build), else REAL_DIMS."""
    try:
        return dims_of(out)
    except (KeyError, TypeError, ValueError):
        pass
    d = dims_from_build(out)
    if d is None and data:
        d = dims_from_data(data, out)
    return d if d is not None else REAL_DIMS


# ----------------------------------------------------------------------------- vehicle rule (D4; 3.1.4)
class VehicleError(ValueError):
    """No drug label matches the vehicle rule."""


@dataclass(frozen=True)
class VehicleRule:
    kind: str     # "prefix" (default) or "name" (--vehicle)
    value: str    # "DMSO" or the label given


def vehicle_rule(option: str | None) -> VehicleRule:
    """None or "" -> VehicleRule("prefix", VEHICLE_PREFIX); else VehicleRule("name", option.strip())."""
    if option is None or not str(option).strip():
        return VehicleRule("prefix", VEHICLE_PREFIX)
    return VehicleRule("name", str(option).strip())


def is_vehicle(labels, rule: VehicleRule) -> np.ndarray:
    """bool per label: prefix rule str(label).upper().startswith(value.upper()); name rule str(label) == value."""
    arr = [str(x) for x in (labels.tolist() if hasattr(labels, "tolist") else list(labels))]
    if rule.kind == "prefix":
        v = rule.value.upper()
        return np.array([x.upper().startswith(v) for x in arr], dtype=bool)
    if rule.kind == "name":
        return np.array([x == rule.value for x in arr], dtype=bool)
    raise ValueError(f"unknown vehicle rule kind {rule.kind!r}")


def vehicle_record(labels, rule: VehicleRule) -> dict:
    """{"rule", "value", "matched": sorted distinct matched labels, "n_labels"}; VehicleError when none matches."""
    arr = [str(x) for x in (labels.tolist() if hasattr(labels, "tolist") else list(labels))]
    hit = is_vehicle(arr, rule)
    matched = sorted({x for x, h in zip(arr, hit) if h})
    if not matched:
        raise VehicleError(f"no drug label matches the vehicle rule ({rule.kind} {rule.value!r}); give the vehicle's "
                           "label with --vehicle")
    return {"rule": rule.kind, "value": rule.value, "matched": matched, "n_labels": len(matched)}


# ----------------------------------------------------------------------------- chunks, memory and disk (3.1.5)
def chunk_size(memory_gb: float, bytes_per_unit: int, n_units: int,
               fixed_gb: float = 0.0, share: float = 0.5, floor: int = 1) -> int:
    """Units per chunk: floor(share * (memory_gb - INTERPRETER_GB - fixed_gb) * 1e9 / bytes_per_unit), at least 1
    and at most n_units. TAHOEMAP_TEST_CHUNKS=min gives min(floor, n_units); =<k> gives min(max(k, floor), n_units)."""
    n_units = int(n_units)
    if n_units <= 0:
        return 0
    floor = max(1, int(floor))
    test = os.environ.get(TEST_CHUNKS_ENV, "").strip()
    if test:
        if test == "min":
            return min(floor, n_units)
        try:
            k = int(test)
        except ValueError:
            raise ValueError(f"{TEST_CHUNKS_ENV}={test!r}: 'min' or a whole number >= 1") from None
        if k < 1:
            raise ValueError(f"{TEST_CHUNKS_ENV}={test!r}: 'min' or a whole number >= 1")
        return min(max(k, floor), n_units)
    avail = float(memory_gb) - INTERPRETER_GB - float(fixed_gb)
    c = math.floor(share * avail * 1e9 / max(1, int(bytes_per_unit))) if avail > 0 else 1
    return min(max(c, 1), n_units)


@dataclass
class Need:
    stage: str
    mem_holds: dict      # name -> GB of each array or table held at the peak, with chunk size at the floor
    disk_bytes: dict     # final output file (OUT-relative path or glob, or "cache:<file>") -> bytes
    tmp_bytes: dict      # "tmp:<OUT-relative path>" -> bytes of each temporary at its largest
    notes: list
    disk_bound: dict = field(default_factory=dict)   # upper bound for keys also in disk_bytes

    @property
    def mem_gb(self) -> float:
        return INTERPRETER_GB + float(sum(self.mem_holds.values()))


def stage_module(stage):
    """The imported module of a stage (STAGE_MODULES)."""
    return importlib.import_module(_module_name(stage))


def mem_need(stage: str, dims: Dims, opts) -> Need | None:
    """The stage module's need(dims, opts); None for a legacy module (or one without need)."""
    if not is_converted(stage):
        return None
    mod = stage_module(stage)
    fn = getattr(mod, "need", None)
    if not callable(fn):
        return None
    n = fn(dims, opts)
    if not isinstance(n, Need):
        raise TypeError(f"{_module_name(stage)}.need returned {type(n).__name__}, not common.Need")
    return n


def _inside_path(child, parent):
    a = os.path.normcase(os.path.realpath(os.path.abspath(child)))
    b = os.path.normcase(os.path.realpath(os.path.abspath(parent)))
    return a == b or a.startswith(b.rstrip(os.sep) + os.sep)


def cache_folder(opts):
    """The reference cache folder of a run (--reference-cache, default OUT/reference/downloads)."""
    rc = getattr(opts, "reference_cache", None)
    out = getattr(opts, "out", None) or ""
    return os.path.abspath(rc) if rc else os.path.join(out, *REFERENCE_CACHE.split("/"))


def _xref_part_list(opts):
    v = getattr(opts, "xref_parts", None)
    if v is None:
        return None
    v = str(v).strip()
    return [] if v in ("", "none") else [x.strip() for x in v.split(",") if x.strip()]


def stage_cleanup(out: str, stage: str, opts) -> dict:
    """What cli removes before a converted stage runs (2.8): {"remove": [(rel, bytes)] files a FileSpec of the stage
    matches, "unmatched": [(rel, bytes)] files of the stage folder no FileSpec matches, "current": bytes of the matched
    files (kept files of a resumable stage included), "unmatched_bytes"}. Nothing for the stages of SWAP_STAGES; the
    reference cache folder is never touched; for xref only the folders of the parts in --xref-parts; a module with
    RESUMABLE = True removes nothing without --redo or --reindex (its kept files count as current)."""
    rec = {"remove": [], "unmatched": [], "current": 0, "unmatched_bytes": 0}
    if not out or not os.path.isdir(out) or stage in SWAP_STAGES:
        return rec
    from . import schema
    matched, unmatched = schema.stage_files(out, stage)
    cache = cache_folder(opts)
    if _inside_path(cache, out):
        crel = os.path.relpath(cache, out).replace(os.sep, "/").rstrip("/") + "/"
        matched = [(r, b) for r, b in matched if not r.startswith(crel)]
        unmatched = [(r, b) for r, b in unmatched if not r.startswith(crel)]
    if stage == XREF_STAGE:
        parts = _xref_part_list(opts)
        if parts is not None:
            homes = tuple(f"{STAGE_DIRS[XREF_STAGE]}/{p}/" for p in parts)
            matched = [(r, b) for r, b in matched if r.startswith(homes)]
            unmatched = [(r, b) for r, b in unmatched if r.startswith(homes)]
    rec["current"] = sum(b for _, b in matched)
    resumable = False
    try:
        resumable = bool(getattr(stage_module(stage), "RESUMABLE", False)) if is_converted(stage) else False
    except ImportError:
        resumable = False
    if resumable and not (getattr(opts, "redo", False) or getattr(opts, "reindex", False)):
        return rec
    rec["remove"], rec["unmatched"] = matched, unmatched
    rec["unmatched_bytes"] = sum(b for _, b in unmatched)
    return rec


def disk_need(stages: list[str], dims: Dims, opts) -> dict:
    """The disk plan of 2.8 for the stages in run order: per converted stage d_j = sum(disk_bytes) - current_j -
    unmatched_j (files under OUT its FileSpecs match now, and files of its folder no FileSpec matches; both removed
    before it runs; 0 without opts.out), the peak max_k (d_1 + ... + d_k + tmp_k), the same with the bounds, and the
    cache keys summed apart (they join the OUT peak when the cache folder lies inside OUT)."""
    out = getattr(opts, "out", None)
    rec = {"stages": {}, "outputs_bytes": 0, "outputs_bound_bytes": 0, "cache_bytes": 0, "peak_bytes": 0,
           "peak_bound_bytes": 0, "tmp_peak_bytes": 0, "legacy": [], "peak_stage": None, "cache_in_out": False}
    cache_in = bool(out) and _inside_path(cache_folder(opts), out)
    rec["cache_in_out"] = cache_in
    cum = cum_b = 0
    for s in stages:
        n = mem_need(s, dims, opts)
        if n is None:
            rec["legacy"].append(s)
            continue
        rec["stages"][s] = n
        keys = {k: int(v) for k, v in n.disk_bytes.items() if not str(k).startswith("cache:")}
        cache = sum(int(v) for k, v in n.disk_bytes.items() if str(k).startswith("cache:"))
        bound = {k: max(v, int(n.disk_bound.get(k, 0))) for k, v in keys.items()}
        rec["outputs_bytes"] += sum(keys.values())
        rec["outputs_bound_bytes"] += sum(bound.values())
        rec["cache_bytes"] += cache
        cl = stage_cleanup(out, s, opts) if out else {"current": 0, "unmatched_bytes": 0}
        cur, unm = cl["current"], cl["unmatched_bytes"]
        add_cache = cache if cache_in else 0
        tmp = sum(int(v) for v in n.tmp_bytes.values())
        cum += sum(keys.values()) + add_cache - cur - unm
        cum_b += sum(bound.values()) + add_cache - cur - unm
        if cum + tmp > rec["peak_bytes"] or rec["peak_stage"] is None:
            rec["peak_bytes"], rec["peak_stage"] = max(rec["peak_bytes"], cum + tmp), s
        rec["peak_bound_bytes"] = max(rec["peak_bound_bytes"], cum_b + tmp)
        rec["tmp_peak_bytes"] = max(rec["tmp_peak_bytes"], tmp)
    rec["peak_bytes"] = max(0, rec["peak_bytes"])
    rec["peak_bound_bytes"] = max(0, rec["peak_bound_bytes"])
    return rec


def free_disk_bytes(path: str) -> int:
    """shutil.disk_usage(...).free of the nearest existing folder of path."""
    p = os.path.abspath(path)
    while not os.path.exists(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return int(shutil.disk_usage(p).free)


def physical_memory_gb() -> float | None:
    """Physical memory in GB: psutil, else /proc/meminfo, else Windows GlobalMemoryStatusEx; None when none works."""
    try:
        import psutil
        return psutil.virtual_memory().total / 1e9
    except Exception:  # noqa: BLE001
        pass
    try:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) * 1024 / 1e9
    except OSError:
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
                return st.ullTotalPhys / 1e9
        except Exception:  # noqa: BLE001
            return None
    return None


def memory_gb_default() -> float:
    """0.8 x physical memory (GB); 8.0 when it cannot be read."""
    m = physical_memory_gb()
    return round(0.8 * m, 2) if m else 8.0


def peak_rss_mb() -> float | None:
    """Peak resident memory of this process in MB (resource.getrusage on POSIX, psutil elsewhere); None if neither."""
    try:
        import resource
        r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round(r / (1024.0 * 1024.0) if sys.platform == "darwin" else r / 1024.0, 1)
    except Exception:  # noqa: BLE001
        pass
    try:
        import psutil
        mi = psutil.Process().memory_info()
        return round(float(getattr(mi, "peak_wset", mi.rss)) / 2 ** 20, 1)
    except Exception:  # noqa: BLE001
        return None


# ----------------------------------------------------------------------------- files (3.1.6)
# Windows: a file that another process has open (without FILE_SHARE_DELETE, as Python, numpy's memmap, pyarrow and
# Excel open files) or memory-mapped, or a read-only one, cannot be replaced or deleted: os.replace / os.remove raise
# PermissionError (WinError 5 or 32), where POSIX always succeeds. Antivirus and sync tools let go within moments.
REPLACE_WAITS = (0.1, 0.2, 0.4, 0.8, 1.5)        # seconds between the tries on Windows (~3 s in all)


def folder(out, name):
    d = os.path.join(out, name)
    os.makedirs(d, exist_ok=True)
    return d


def mark_output(out):
    """The old scripts index every parquet under the data folder unless the folder holds this marker."""
    os.makedirs(out, exist_ok=True)
    p = os.path.join(out, ".not_tahoe_input")
    if not os.path.exists(p):
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("tahoemap output: not Tahoe-100M input data\n")


class FileInUse(PermissionError):
    """Windows: a file of the output could not be replaced or removed (another program has it open, or it is
    read-only), or a folder could not be moved (a program has a file in it open). str() names the file or folder,
    the programs that may hold it and what to do."""

    def __init__(self, path, cause=None, verb="replace"):
        super().__init__(in_use_text(path, cause, verb))
        self.path = path


def in_use_text(path, cause=None, verb="replace") -> str:
    """The message of FileInUse: the file or folder, the programs that may hold it, and what to do."""
    if verb == "move":
        return (f"Cannot move the folder {path}" + (f" ({cause})" if cause else "") + ": a program has a file in it "
                "open (a browser or a file window showing it, a copy, a sync or antivirus tool), and on Windows a "
                "folder with a file in use cannot be moved. Close it and run the same command again (the files "
                "written before are kept; the stage is redone).")
    return (f"Cannot {verb} {path}" + (f" ({cause})" if cause else "") + ": another program has it open, and on "
            "Windows a file in use (or memory-mapped) cannot be replaced or deleted. Programs that may hold it: a "
            "look-up or a Python / Jupyter session reading this output - or the other copy of a duplicate, whose "
            "big arrays are the same files (hard links) -, Excel with one of its CSV files open, or a sync or "
            "antivirus tool; or the file is read-only. Close it and run the same command again (the files written "
            "before are unchanged; the stage is redone).")


def replace_file(tmp, dst):
    """os.replace(tmp, dst). On Windows a file in use cannot be replaced: tried again for ~3 s, then tmp is removed
    and FileInUse (a PermissionError) raised, naming the file. A folder (the explorer's swap) is never removed: the
    message names the folder that could not be moved. Elsewhere exactly os.replace."""
    if os.name != "nt":
        return os.replace(tmp, dst)
    for w in REPLACE_WAITS + (None,):
        try:
            return os.replace(tmp, dst)
        except PermissionError as e:
            if w is None:
                if os.path.isdir(tmp):
                    raise FileInUse(tmp, f"to {dst}; {type(e).__name__}: {e}", "move") from e
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                raise FileInUse(dst, f"{type(e).__name__}: {e}") from e
            time.sleep(w)


def remove_file(path):
    """os.remove(path), with replace_file's retries and message on Windows."""
    if os.name != "nt":
        return os.remove(path)
    for w in REPLACE_WAITS + (None,):
        try:
            return os.remove(path)
        except PermissionError as e:
            if w is None:
                raise FileInUse(path, f"{type(e).__name__}: {e}") from e
            time.sleep(w)


def retry_io(fn, waits=(0.2, 0.5, 1.0, 2.0)):
    """fn(), tried again after each wait while it raises OSError (a file held for a moment by another program, a
    full disk freed); the last error is raised."""
    for w in waits:
        try:
            return fn()
        except OSError:
            time.sleep(w)
    return fn()


def save_npy(path, arr):
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        np.save(fh, arr)
    replace_file(tmp, path)


def open_memmap(path, shape, dtype):
    return np.lib.format.open_memmap(path, mode="w+", dtype=dtype, shape=tuple(int(s) for s in shape))


def load_npy(path, mmap=True):
    return np.load(path, mmap_mode="r" if mmap else None)


def close_memmap(arr) -> None:
    """Closes the memory map of an np.memmap (or of its base); no-op for anything else. Needed before os.replace or a
    delete on Windows."""
    seen = set()
    a = arr
    while a is not None and id(a) not in seen:
        seen.add(id(a))
        mm = getattr(a, "_mmap", None)
        if mm is not None:
            try:
                if isinstance(a, np.memmap):
                    a.flush()
            except (ValueError, OSError):
                pass
            try:
                mm.close()
            except (ValueError, OSError, BufferError):
                pass
            try:
                a._mmap = None
            except AttributeError:
                pass
        a = getattr(a, "base", None)


def write_parquet(df, path):
    tmp = path + ".tmp"
    df.to_parquet(tmp, index=False)
    replace_file(tmp, path)


def write_csv(df, path):
    tmp = path + ".tmp"
    df.to_csv(tmp, index=False)
    replace_file(tmp, path)


def _json_ready(obj, path="$"):
    """obj with numpy scalars, arrays, paths, dates and tuples turned into JSON types and NaN / +-inf into None;
    TypeError naming the key path for any other type."""
    if obj is None or isinstance(obj, (bool, str)):
        return obj
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, np.ndarray):
        return [_json_ready(x, f"{path}[{i}]") for i, x in enumerate(obj.tolist())]
    if isinstance(obj, os.PathLike):
        return os.fspath(obj)
    if isinstance(obj, (datetime.date, datetime.datetime)):
        return obj.isoformat()
    if isinstance(obj, dict):
        res = {}
        for k, v in obj.items():
            if isinstance(k, (np.integer, np.bool_)):
                k = k.item()
            if not isinstance(k, (str, int, float, bool)) and k is not None:
                raise TypeError(f"write_json: key {k!r} at {path} has type {type(k).__name__}")
            res[k] = _json_ready(v, f"{path}.{k}")
        return res
    if isinstance(obj, (list, tuple)):
        return [_json_ready(x, f"{path}[{i}]") for i, x in enumerate(obj)]
    raise TypeError(f"write_json: value at {path} has type {type(obj).__name__} (not JSON: give a number, string, "
                    "list or dict)")


def write_json(obj, path: str) -> None:
    """JSON with indent 1 written atomically (tmp file, then replace_file). numpy integer / floating / bool and
    arrays, os.PathLike, dates and tuples are converted; float NaN, +inf and -inf are written as null (the file's
    FileSpec declares those keys nullable); any other type raises TypeError naming the key path."""
    ready = _json_ready(obj)
    tmp = str(path) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(ready, fh, indent=1, allow_nan=False)
    replace_file(tmp, path)


def read_json(path: str, default=None):
    """The parsed JSON file, or `default` when it is missing or unreadable."""
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def read_effects_index(fxd):
    """The index tables of atlas/effects with stable dtypes (dose and plate are strings, as the atlas wrote them)."""
    str_cols = {"sample": str, "plate": str, "dose": str, "drug": str, "well": str, "cell_line_id": str}
    genes = pd.read_csv(os.path.join(fxd, "genes.csv"), dtype={"symbol": str, "label": str, "kind": str})
    wells = pd.read_csv(os.path.join(fxd, "wells.csv"), dtype=str_cols, keep_default_na=False,
                        na_values=[""])
    for c in ("drug", "dose", "plate", "sample", "well"):
        if c in wells:
            wells[c] = wells[c].fillna("").astype(str)
    wells["is_dmso"] = wells["is_dmso"].astype(str).str.lower().isin(["true", "1"])
    for c in ("used_in_drugdose", "unreliable_plate", "position_not_correctable"):
        if c in wells:
            wells[c] = wells[c].astype(str).str.lower().isin(["true", "1"])
    dd = pd.read_csv(os.path.join(fxd, "drugdose.csv"), dtype={"drug": str, "dose": str, "plates": str,
                                                                "wells": str, "flags": str},
                     keep_default_na=False, na_values=[""])
    dd["flags"] = dd["flags"].fillna("").astype(str)
    lines = pd.read_csv(os.path.join(fxd, "lines.csv"), dtype={"cell_line_id": str})
    plates = pd.read_csv(os.path.join(fxd, "plates.csv"), dtype={"plate": str})
    info = {}
    p = os.path.join(os.path.dirname(fxd), "info.json")
    for cand in (os.path.join(fxd, "info.json"), p):
        if os.path.exists(cand):
            with open(cand, encoding="utf-8") as fh:
                info.update(json.load(fh))
    return {"genes": genes, "wells": wells, "drugdose": dd, "lines": lines, "plates": plates, "info": info}


# ----------------------------------------------------------------------------- schema-checked writers and readers
def _rel(rel):
    return str(rel).replace("\\", "/").lstrip("/")


def _abs(out, rel):
    return os.path.join(out, *_rel(rel).split("/"))


def _spec_or_raise(rel):
    from . import schema
    spec = schema.spec_for(_rel(rel))
    if spec is None:
        raise schema.SchemaError(f"no FileSpec matches {_rel(rel)}: declare it in the package's schema part")
    return spec


def _check_array(out, rel, shape, dtype):
    from . import schema
    spec = _spec_or_raise(rel)
    probs = schema.check_array_shape(spec, tuple(int(s) for s in shape), np.dtype(dtype), out)
    if probs:
        raise schema.SchemaError(f"{_rel(rel)}: " + "; ".join(probs))
    return spec


class BlockWriter:
    """The writer open_array(..., blocks=True) yields: each `w[rows, cols] = block` maps the tmp file, writes the block,
    flushes and closes the map, so resident memory stays at one block and no map is open at the replace."""

    def __init__(self, tmp, shape, dtype):
        self.path = tmp
        self.shape = tuple(int(s) for s in shape)
        self.dtype = np.dtype(dtype)
        m = np.lib.format.open_memmap(tmp, mode="w+", dtype=self.dtype, shape=self.shape)
        close_memmap(m)
        del m

    def __setitem__(self, index, block) -> None:
        m = np.lib.format.open_memmap(self.path, mode="r+")
        try:
            m[index] = block
            m.flush()
        finally:
            close_memmap(m)
            del m

    def __getitem__(self, index):
        m = np.lib.format.open_memmap(self.path, mode="r")
        try:
            return np.array(m[index])
        finally:
            close_memmap(m)
            del m


@contextlib.contextmanager
def open_array(out: str, rel: str, shape: tuple, dtype, blocks: bool = False):
    """An array file written through its FileSpec: validates dtype, axes and shape; yields an np.memmap of
    <rel>.tmp (blocks=True: a BlockWriter); on exit flushes, closes the map and replaces the file; on error closes
    and removes the tmp file."""
    _check_array(out, rel, shape, dtype)
    path = _abs(out, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    w = BlockWriter(tmp, shape, dtype) if blocks else open_memmap(tmp, shape, dtype)
    try:
        yield w
    except BaseException:
        if not blocks:
            close_memmap(w)
        del w
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    if not blocks:
        w.flush()
        close_memmap(w)
    del w
    replace_file(tmp, path)


def write_array(arr, out: str, rel: str) -> None:
    """save_npy of arr after checking it against its FileSpec (dtype, axes, shape)."""
    arr = np.asarray(arr)
    _check_array(out, rel, arr.shape, arr.dtype)
    path = _abs(out, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    save_npy(path, arr)


def write_table(df, out: str, rel: str, row_group_rows: int | None = None) -> None:
    """A table checked by schema.validate_frame (columns, dtypes, roles and order) and written as its FileSpec's kind
    (parquet, csv, tsv)."""
    from . import schema
    spec = _spec_or_raise(rel)
    probs = schema.validate_frame(df, spec)
    if probs:
        raise schema.SchemaError(f"{_rel(rel)}: " + "; ".join(probs))
    path = _abs(out, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    if spec.kind == "parquet":
        df.to_parquet(tmp, index=False, row_group_size=row_group_rows)
    elif spec.kind in ("csv", "tsv"):
        df.to_csv(tmp, index=False, sep="\t" if spec.kind == "tsv" else ",")
    else:
        raise schema.SchemaError(f"{_rel(rel)}: write_table writes parquet, csv or tsv, not {spec.kind}")
    replace_file(tmp, path)


def parts_path(path):
    """<stem>_parts.json beside a partitioned table."""
    stem, _ = os.path.splitext(path)
    return stem + "_parts.json"


class PartWriter:
    """A partitioned parquet table: one row group per write(df), each sorted by `key`, key ranges of row groups not
    overlapping; close() writes <stem>_parts.json ({"format": 1, "key", "rows", "row_groups": [{"rows", "key_lo",
    "key_hi"}]}) and replaces the file atomically."""

    def __init__(self, out: str, rel: str, key: str):
        self.out, self.rel, self.key = out, _rel(rel), key
        self.spec = _spec_or_raise(rel)
        if self.spec.kind != "parquet":
            raise ValueError(f"{self.rel}: PartWriter writes parquet only")
        self.path = _abs(out, rel)
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.tmp = self.path + ".tmp"
        self.groups = []
        self.rows = 0
        self._w = None
        self._schema = None

    def write(self, df) -> None:
        import pyarrow as pa
        import pyarrow.parquet as pq
        from . import schema
        probs = schema.validate_frame(df, self.spec)
        if probs:
            raise schema.SchemaError(f"{self.rel}: " + "; ".join(probs))
        if not len(df):
            return
        k = df[self.key].to_numpy()
        if np.any(k[1:] < k[:-1]):
            raise ValueError(f"{self.rel}: a row group must be sorted by {self.key}")
        lo, hi = int(k[0]), int(k[-1])
        if self.groups and lo <= self.groups[-1]["key_hi"]:
            raise ValueError(f"{self.rel}: key range {lo}..{hi} overlaps the previous row group "
                             f"(up to {self.groups[-1]['key_hi']})")
        tbl = pa.Table.from_pandas(df, preserve_index=False)
        if self._w is None:
            self._schema = tbl.schema
            self._w = pq.ParquetWriter(self.tmp, self._schema)
        else:
            tbl = tbl.cast(self._schema)
        self._w.write_table(tbl, row_group_size=max(1, len(df)))
        self.groups.append({"rows": int(len(df)), "key_lo": lo, "key_hi": hi})
        self.rows += int(len(df))

    def close(self) -> None:
        import pyarrow.parquet as pq
        if self._w is None:
            from . import schema
            empty = pd.DataFrame({c.name: pd.Series([], dtype=schema.pandas_dtype(c.dtype))
                                  for c in self.spec.columns})
            empty.to_parquet(self.tmp, index=False)
        else:
            self._w.close()
            self._w = None
            pf = pq.ParquetFile(self.tmp)
            if pf.metadata.num_row_groups != len(self.groups):
                raise ValueError(f"{self.rel}: {pf.metadata.num_row_groups} row groups written, "
                                 f"{len(self.groups)} expected")
            del pf
        rec = {"format": 1, "key": self.key, "rows": self.rows, "row_groups": self.groups}
        replace_file(self.tmp, self.path)
        write_json(rec, parts_path(self.path))

    def __enter__(self):
        return self

    def __exit__(self, et, ev, tb):
        if et is None:
            self.close()
        else:
            if self._w is not None:
                try:
                    self._w.close()
                except Exception:  # noqa: BLE001
                    pass
            try:
                os.remove(self.tmp)
            except OSError:
                pass


def read_rows(out: str, rel: str, columns: list[str] | None = None,
              key_range: tuple[int, int] | None = None, keys=None) -> pd.DataFrame:
    """Rows of a partitioned table: only the row groups overlapping key_range (inclusive) or holding keys are read;
    rows are filtered by the key column even when `columns` leaves it out; columns in the order asked."""
    import pyarrow.parquet as pq
    path = _abs(out, rel)
    parts = read_json(parts_path(path))
    pf = pq.ParquetFile(path)
    try:
        if parts is None:
            key = None
            groups = list(range(pf.metadata.num_row_groups))
        else:
            key = parts["key"]
            rg = parts["row_groups"]
            want = np.unique(np.asarray(keys, dtype=np.int64)) if keys is not None else None
            groups = []
            for i, g in enumerate(rg):
                if key_range is not None and (g["key_hi"] < key_range[0] or g["key_lo"] > key_range[1]):
                    continue
                if want is not None and not np.any((want >= g["key_lo"]) & (want <= g["key_hi"])):
                    continue
                groups.append(i)
        if (key_range is not None or keys is not None) and key is None:
            raise ValueError(f"{_rel(rel)}: not a partitioned table (no {os.path.basename(parts_path(path))})")
        cols = list(columns) if columns is not None else None
        read_cols = None if cols is None else list(dict.fromkeys(cols + ([key] if key else [])))
        if groups:
            df = pf.read_row_groups(groups, columns=read_cols).to_pandas()
        else:
            df = pf.schema_arrow.empty_table().to_pandas()
            if read_cols is not None:
                df = df[read_cols]
    finally:
        del pf
    if key is not None:
        m = np.ones(len(df), dtype=bool)
        kv = df[key].to_numpy()
        if key_range is not None:
            m &= (kv >= key_range[0]) & (kv <= key_range[1])
        if keys is not None:
            m &= np.isin(kv, np.asarray(keys))
        df = df[m].reset_index(drop=True)
    if cols is not None:
        df = df[cols]
    return df


# ----------------------------------------------------------------------------- stamps (2.5; 3.1.7)
def read_stamp(out, stage):
    p = os.path.join(out, "stages", stage + ".json")
    if not os.path.exists(p):
        return None
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


BUILD_RECORD_KEYS = ("partial", "limit_files", "file_list_source", "n_files_missing")


def stamp_stage(out: str, stage: str, version: int, info: dict | None = None, *, options: dict | None = None,
                vehicle: dict | None = None, minutes: float | None = None) -> None:
    """OUT/stages/<stage>.json (2.5): stage, version, contract, finished, minutes, peak memory, options in force,
    vehicle record, inputs (version and finish time of each stage of STAGE_READS with a stamp; the build record in
    inputs.build), flag test modes, skipped stages and the stage's info. Legacy callers passing only
    (out, stage, version, info) keep working."""
    from . import flags
    info = dict(info or {})
    inputs = {}
    act = active_stages()
    for s in STAGE_READS.get(stage, ()):
        if s not in act and LEGACY_STAGES.get(s) in act:
            s = LEGACY_STAGES[s]                # the legacy stage that runs in its place (direction)
        st = read_stamp(out, s)
        if not st:
            continue
        rec = {"version": st.get("version"), "finished": st.get("finished")}
        if s == "build":
            bi = st.get("info") or {}
            for k in BUILD_RECORD_KEYS:
                if k in bi:
                    rec[k] = bi[k]
        inputs[s] = rec
    skipped = info.pop("skipped", []) if isinstance(info.get("skipped"), list) else []
    if options is None:                 # a legacy caller: options of the e1e107c info form, else the stamp's own
        old = read_stamp(out, stage) or {}
        options = info.pop("options", None) if isinstance(info.get("options"), dict) else None
        if options is None:
            options = old.get("options") if isinstance(old.get("options"), dict) else {}
        if vehicle is None:
            vehicle = old.get("vehicle")
        if minutes is None:
            minutes = old.get("minutes")
    rec = {"stage": stage, "version": version, "contract": CONTRACT,
           "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
           "minutes": None if minutes is None else round(float(minutes), 3),
           "peak_rss_mb": peak_rss_mb(), "peak_private_gb": None,
           "options": dict(options or {}), "vehicle": vehicle, "inputs": inputs,
           "flags_mode": {"flags": flags.mode(), "thresholds": flags.thresholds_mode()},
           "skipped": list(skipped), "info": info}
    d = folder(out, "stages")
    write_json(rec, os.path.join(d, stage + ".json"))


# ----------------------------------------------------------------------------- p, q and numbers in text (3.1.8)
_LN10 = math.log(10.0)


def log10_p_from_z(z: np.ndarray, sided: str = "two") -> np.ndarray:
    """float64 log10 p of z under the standard normal: "two" log10(2) + log_ndtr(-|z|)/ln 10; "up" log_ndtr(-z)/ln 10;
    "down" log_ndtr(z)/ln 10. NaN stays NaN."""
    from scipy.special import log_ndtr
    z = np.asarray(z, dtype=np.float64)
    if sided == "two":
        return np.minimum(math.log10(2.0) + log_ndtr(-np.abs(z)) / _LN10, 0.0)
    if sided == "up":
        return log_ndtr(-z) / _LN10
    if sided == "down":
        return log_ndtr(z) / _LN10
    raise ValueError(f"sided must be 'two', 'up' or 'down', not {sided!r}")


BH_BLOCK = 1 << 20        # tests per block of the rank term in bh_log10


def bh_bytes(n_tests: int, dtype=np.float64) -> int:
    """Upper bound of the memory bh_log10 holds at its peak for n_tests tests (for need() functions, 3.1.5):
    20 bytes per test (int32 order, float64 sorted copy, float64 result; 24 while the int64 argsort output is turned
    into int32 it is 12), +8 per test when the input is not a contiguous float64 array (its float64 copy), +8 per test
    above 2**31 tests (int64 order), plus three float64 blocks of BH_BLOCK for the rank term."""
    n = int(n_tests)
    per = 20 + (0 if np.dtype(dtype) == np.float64 else 8) + (8 if n >= 2 ** 31 else 0)
    return per * n + 3 * 8 * min(n, BH_BLOCK)


def bh_log10(log10_p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg in log space over the finite entries: log10_q(i) = min over j with rank >= rank(i) of
    (log10_p(j) + log10(m / rank(j))), clipped at 0; NaN stays NaN; m = number of finite p (-inf counts: p = 0).
    float64. Memory: holds common.bh_bytes(n) at its peak (about 20 bytes per test for a float64 input)."""
    lp = np.asarray(log10_p, dtype=np.float64)
    flat = lp.reshape(-1)
    n = flat.size
    m = n - int(np.count_nonzero(np.isnan(flat))) - int(np.count_nonzero(flat == np.inf))
    if m == 0:
        return np.full(lp.shape, np.nan, dtype=np.float64)
    # stable argsort puts +inf and NaN last: its first m positions are the finite and -inf entries in value order
    order = np.argsort(flat, kind="stable")[:m]
    if n < 2 ** 31:
        order = order.astype(np.int32)
    adj = flat[order]
    for a in range(0, m, BH_BLOCK):
        b = min(m, a + BH_BLOCK)
        adj[a:b] += np.log10(m / np.arange(a + 1, b + 1, dtype=np.float64))
    rev = adj[::-1]
    np.minimum.accumulate(rev, out=rev)
    np.minimum(adj, 0.0, out=adj)
    res = np.full(lp.shape, np.nan, dtype=np.float64)
    res.reshape(-1)[order] = adj
    return res


def q_from_log10(log10_q: np.ndarray, dtype=np.float32) -> np.ndarray:
    """10 ** log10_q cast to dtype (values below the smallest the dtype holds become 0; NaN stays NaN)."""
    with np.errstate(under="ignore", over="ignore"):
        return np.power(10.0, np.asarray(log10_q, dtype=np.float64)).astype(dtype)


def fmt_q(q=None, fmt="{:.0e}", log10_q=None) -> str:
    """A q value as text. log10_q given: 'm' + 'e' + exponent from the log form (e.g. '3e-52'), never the float32
    underflow; '' for NaN. Else (deprecated path): '' for None or NaN, Q_ZERO for exactly 0, else fmt.format(q)."""
    if log10_q is not None:
        try:
            v = float(log10_q)
        except (TypeError, ValueError):
            return ""
        if not math.isfinite(v):
            return "" if v != v or v > 0 else "0"
        e = math.floor(v)
        m = 10 ** (v - e)
        digits = 0
        mt = re.match(r"\{:\.(\d+)[eEgf]\}", fmt or "")
        if mt:
            digits = int(mt.group(1))
        mtxt = f"{m:.{digits}f}"
        if float(mtxt) >= 10.0:
            e += 1
            mtxt = f"{m / 10:.{digits}f}"
        sign = "-" if e < 0 else "+"
        return f"{mtxt}e{sign}{abs(e):02d}"
    if q is None:
        return ""
    try:
        if q != q:
            return ""
        if q == 0:
            return Q_ZERO
    except (TypeError, ValueError):
        return ""
    return fmt.format(q)


def fmt_num(x, digits: int = 6) -> str:
    """'' for None / NaN; ints without a decimal point; else '{:.{digits}g}'."""
    if x is None:
        return ""
    if isinstance(x, (bool, np.bool_)):
        return str(bool(x))
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    try:
        v = float(x)
    except (TypeError, ValueError):
        return str(x)
    if v != v:
        return ""
    return f"{v:.{int(digits)}g}"


# ----------------------------------------------------------------------------- lists and caps (A4; 3.1.9)
def cap_rows(n_rows: int, n: int | None) -> np.ndarray:
    """np.arange(min(n_rows, n)) (all rows when n is None): a shown list is the first n rows of its declared order."""
    n_rows = int(n_rows)
    return np.arange(n_rows if n is None else max(0, min(n_rows, int(n))))


def k_of_n(k: int, n: int, path: str | None = None) -> str:
    """'15 of 1,132 (all: tables/drugdoses.parquet)'; k == n gives 'all 1,132'."""
    k, n = int(k), int(n)
    if k >= n:
        return f"all {n:,}"
    return f"{k:,} of {n:,}" + (f" (all: {path})" if path else "")


# ----------------------------------------------------------------------------- parameters a surface prints (3.1.10)
def parameters(out: str, stage: str) -> dict:
    """info.json["parameters"] of a stage (the values the run used); {} when absent."""
    info = read_json(os.path.join(out, *STAGE_DIRS[stage].split("/"), "info.json")) or {}
    return dict(info.get("parameters") or {})


def stage_records(stage: str) -> dict:
    """The two records a converted stage writes into its info.json (3.1.10, 4.5): {"parameters":
    schema.parameters_record(stage), "flag_thresholds": flags.thresholds_in_effect(stage)}. Call it in the stage's run
    (cli configured the flags before), then info.update(common.stage_records(stage)). The stage's info.json FileSpec
    declares the units with schema.info_record_cols()."""
    from . import flags, schema
    return {"parameters": schema.parameters_record(stage), "flag_thresholds": flags.thresholds_in_effect(stage)}


# ----------------------------------------------------------------------------- names (S1)
_BAD = re.compile(r'[<>:"/\\|?*#^\[\]\x00-\x1f\x7f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


def safe_filename(name: str, max_len: int = 80) -> str:
    """A file name Windows, POSIX and Obsidian accept: <>:"/\\|?* and control characters (and Obsidian's # ^ [ ])
    -> '_'; runs of spaces -> one; leading spaces and trailing dots and spaces removed; a Windows reserved stem (CON,
    PRN, AUX, NUL, COM1-9, LPT1-9, any case, with or without an extension) -> '_' + name; cut to max_len characters;
    '' -> '_'."""
    s = _BAD.sub("_", str(name))
    s = re.sub(r" {2,}", " ", s).strip(" ").rstrip(". ")
    if s.split(".")[0].upper() in _RESERVED:
        s = "_" + s
    s = s[:max(1, int(max_len))].rstrip(". ")
    return s or "_"


def unique_names(titles: list[str], keys: list[str]) -> list[str]:
    """safe_filename of each title; titles equal after casefold form a collision group and every member gets the
    suffix ' (<key>)'; a title cut by safe_filename gets it too."""
    titles, keys = [str(t) for t in titles], [str(k) for k in keys]
    if len(titles) != len(keys):
        raise ValueError("unique_names: titles and keys differ in length")
    base = [safe_filename(t) for t in titles]
    full = [safe_filename(t, max_len=10 ** 6) for t in titles]
    groups = {}
    for i, b in enumerate(base):
        groups.setdefault(b.casefold(), []).append(i)
    res = []
    for i, b in enumerate(base):
        if len(groups[b.casefold()]) > 1 or len(full[i]) > len(b):
            sfx = safe_filename(f" ({keys[i]})", max_len=10 ** 6)
            sfx = " " + sfx if not sfx.startswith(" ") else sfx
            res.append(safe_filename(b[:max(1, 80 - len(sfx))].rstrip(". ") + sfx, max_len=10 ** 6))
        else:
            res.append(b)
    return res


def read_text_file(path):
    """The text of a small file someone wrote by hand (a keys list, an --only list): UTF-8 with or without a BOM, or
    UTF-16 with a BOM (what Windows PowerShell 5.1 writes for `>` and Out-File; Notepad's 'UTF-8 with BOM')."""
    with open(path, "rb") as fh:
        raw = fh.read()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")


# ----------------------------------------------------------------------------- signs in console text
# the signs the package prints, and their ASCII forms for a console or redirect whose encoding lacks them (a Windows
# code page: cp1252, cp437, ...)
SIGNS_ASCII = {"≥": ">=", "≤": "<=", "−": "-", "–": "-", "—": "-", "…": "...",
               "×": "x", "·": "-"}


def ascii_signs(text):
    """text with the ASCII form of every sign in ASCII_FALLBACK."""
    for ch, rep in ASCII_FALLBACK.items():
        if ch in text:
            text = text.replace(ch, rep)
    return text


def encodable(text, encoding):
    """text as `encoding` can hold it: unchanged when it can; else each sign of ASCII_FALLBACK that the encoding
    lacks becomes its ASCII form, and any other character it cannot hold a '?'. An unknown encoding: unchanged."""
    try:
        text.encode(encoding)
        return text
    except UnicodeEncodeError:
        pass
    except LookupError:
        return text
    for ch, rep in ASCII_FALLBACK.items():
        if ch in text:
            try:
                ch.encode(encoding)
            except UnicodeEncodeError:
                text = text.replace(ch, rep)
    return text.encode(encoding, errors="replace").decode(encoding)


def printable(text, stream=None):
    """text as the output stream (default sys.stdout) can show it (encodable): the one function every console
    printer uses."""
    stream = sys.stdout if stream is None else stream
    return encodable(text, getattr(stream, "encoding", None) or "utf-8")


# ----------------------------------------------------------------------------- deprecated names (3.7)
# Kept importable with their e1e107c meaning for the modules that are not converted yet; converted modules never use
# them (test_contract.ft_scan, deprecated_unused). Each value is the package whose landing ends the need; the
# standing request plan/requests/contract--final.md deletes them in round 9.
DEPRECATED = {
    "NB_FLAG": "explorer-app", "NB_TOP": "explorer-app", "NB_CLEARED": "explorer-app", "TL_DD": "explorer-app",
    "TL_RISE": "explorer-app", "ARTIFACT_FLAGS": "explorer-app", "CAVEAT_FLAGS": "explorer-app",
    "FLAG_TEXT": "explorer-app", "has_artifact": "explorer-app", "Q_ZERO": "explorer-app",
    "Q_ZERO_TEXT": "explorer-app", "ALERT": "explorer-app", "ALERT_ASCII": "explorer-app", "ARROW": "explorer-app",
    "ARROW_ASCII": "explorer-app", "LEGACY_SIGNS": "explorer-app", "cap_keep": "explorer-app",
    "marked_names": "explorer-app", "stable_seed": "explorer-app",
}
NB_FLAG = "like a neighbouring well"
NB_TOP = "like a neighbouring well (top dose)"
NB_CLEARED = "like a neighbouring well (not this gene)"
TL_DD = "translation inhibitor"
TL_RISE = "rise under a translation inhibitor"
ARTIFACT_FLAGS = ("toxic", "transcription drop", "cell-cycle shift", "unreliable plate only",
                  "position not correctable", "position correction uncertain", "wells disagree", NB_FLAG)
CAVEAT_FLAGS = (NB_TOP, NB_CLEARED, TL_DD, TL_RISE)
FLAG_TEXT = {
    NB_FLAG: "Many genes this drug-dose changes are changed the same way, more strongly, in a well right next to it on "
             "the same plate (another compound), and the drug's higher doses do not change them. The signal may have "
             "come from that well (carried over, or a local problem on that part of the plate). Artifact flag for "
             "these genes.",
    NB_CLEARED: "This drug-dose shares much of its signature with a neighbouring well, but the neighbour does not "
                "change this gene the same way, so this value is not under that suspicion. Not an artifact flag.",
    NB_TOP: "At the drug's top dose many genes it changes are changed the same way in a neighbouring well (another "
            "compound), and its lower doses do not change them. With no higher dose to check, the data cannot tell a "
            "carried-over signal from a real effect. Not an artifact flag.",
    TL_DD: "The drug stops protein synthesis (tahoemap/data/drug_classes.json). Not an artifact flag.",
    TL_RISE: "Rise under a translation inhibitor: the drug stops protein synthesis, which raises many short-lived "
             "mRNAs whatever their pathway (the proteins that switch their genes off or break them down are no longer "
             "made). Read it as possible mRNA stabilisation, not as activation of the gene's pathway. Not an artifact "
             "flag.",
}
Q_ZERO = "< 1e-45"
Q_ZERO_TEXT = "below 1e-45, the smallest number a float32 can hold (stored as 0)"
ALERT = "⚠"
ALERT_ASCII = "!"
ARROW = "→"
ARROW_ASCII = "->"
LEGACY_SIGNS = {ALERT: ALERT_ASCII, ARROW: ARROW_ASCII, "←": "<-"}
ASCII_FALLBACK = {**LEGACY_SIGNS, **SIGNS_ASCII}


def has_artifact(flags):
    """Deprecated (e1e107c meaning): True when any token of a '; '-joined flag string is one of ARTIFACT_FLAGS."""
    return any(t in ARTIFACT_FLAGS for t in str(flags or "").split("; "))


def cap_keep(alert, n):
    """Deprecated (e1e107c meaning; converted modules use cap_rows): the n first items, and any of the n first items
    without an alert that fall beyond them, in rank order. Returns their positions (ascending). n None: all."""
    alert = np.asarray(alert, dtype=bool)
    if n is None:
        return np.arange(alert.size)
    keep = np.zeros(alert.size, dtype=bool)
    keep[:max(0, int(n))] = True
    keep[np.flatnonzero(~alert)[:max(0, int(n))]] = True
    return np.flatnonzero(keep)


def marked_names(txt, n=None, exclude=""):
    """Deprecated (e1e107c meaning): the names of a ', '-joined list, first ones first, a marked name ending in the
    alert sign, without `exclude`, cut at n by cap_keep's rule. Returns the names as written, marks included."""
    names = [x.strip() for x in str(txt if txt is not None and txt == txt else "").split(", ") if x.strip()]
    names = [x for x in names if x.rstrip(ALERT).rstrip() != exclude or not exclude]
    if n is None or len(names) <= n:
        return names
    unmarked = [i for i, x in enumerate(names) if not x.endswith(ALERT)]
    keep = set(range(n)) | set(unmarked[:n])
    return [x for i, x in enumerate(names) if i in keep]


def stable_seed(*parts):
    """Deprecated (converted modules use keys.label_free_seed): a seed that is the same in every process and on every
    machine (Python's hash() is salted)."""
    h = hashlib.blake2b("|".join(str(p) for p in parts).encode(), digest_size=8).digest()
    return int.from_bytes(h, "little") % (2 ** 32)


# ----------------------------------------------------------------------------- HTTPS
# Windows: Python checks a server's certificate against a snapshot of the Windows certificate stores, and Windows adds
# a root certificate to them only when one of its own programs first needs it. So a site whose root that PC has not
# met yet (Go Daddy's, for ftp.ensembl.org and ftp.ncbi.nlm.nih.gov) fails in Python with CERTIFICATE_VERIFY_FAILED
# ("self-signed certificate in certificate chain") while a browser or curl.exe opens it. The truststore package hands
# the check to Windows itself, which fetches such a root (and accepts the roots the PC accepts: also one an antivirus
# or a company network installed to inspect HTTPS).
CERT_HINT = ("the server's certificate could not be verified: on Windows install truststore "
             "(python -m pip install truststore) so that Windows checks it; on a network that inspects HTTPS, the "
             "inspecting certificate must be installed as a root on this computer")
_SSL = {}


def https_context():
    """The SSL context for this package's downloads: on Windows truststore's (the package, else the copy pip ships
    with), which verifies with Windows' own certificate check; elsewhere, or without it, None (Python's default)."""
    if "ctx" not in _SSL:
        ctx = None
        if os.name == "nt":
            import importlib
            import ssl
            for mod in ("truststore", "pip._vendor.truststore"):
                try:
                    ctx = importlib.import_module(mod).SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                    break
                except Exception:  # noqa: BLE001  (not installed, or too old a Python for it)
                    continue
        _SSL["ctx"] = ctx
    return _SSL["ctx"]


def _cert_failure(e):
    import ssl
    return isinstance(e, ssl.SSLCertVerificationError) or isinstance(getattr(e, "reason", None),
                                                                     ssl.SSLCertVerificationError)


def urlopen(req, timeout):
    """urllib.request.urlopen with https_context(). A certificate that fails verification is tried once more against
    certifi's list of roots (the roots browsers accept; when certifi is installed), before the error is raised."""
    import urllib.request
    try:
        return urllib.request.urlopen(req, timeout=timeout, context=https_context())
    except OSError as e:                                   # urllib.error.URLError is an OSError
        if not _cert_failure(e):
            raise
        try:
            import ssl

            import certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
        except Exception:  # noqa: BLE001
            raise e from None
        try:
            return urllib.request.urlopen(req, timeout=timeout, context=ctx)
        except OSError as e2:
            if _cert_failure(e2):
                raise e from None                          # the first error, with its own message
            raise


def describe_url_error(e):
    """An exception of a download as text, with CERT_HINT for a certificate that could not be verified."""
    return f"{type(e).__name__}: {e}" + (f" ({CERT_HINT})" if _cert_failure(e) else "")


# ----------------------------------------------------------------------------- links, git
def is_link(path):
    """A symbolic link or (Windows) a directory junction. os.path.islink is False for a junction - what
    --reuse-atlas makes on Windows without symlink rights (mklink /J) - and os.walk descends into one."""
    if os.path.islink(path):
        return True
    isj = getattr(os.path, "isjunction", None)            # Python 3.12+ (False on POSIX)
    if isj is not None:
        return bool(isj(path))
    if os.name != "nt":
        return False
    try:                                                  # Python 3.10 / 3.11 on Windows
        return getattr(os.lstat(path), "st_reparse_tag", 0) == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT",
                                                                         0xA0000003)
    except OSError:
        return False


def find_git():
    """git: $TAHOE_GIT, then PATH, then the usual Git for Windows / MinGit places; None when there is none."""
    env = os.environ.get("TAHOE_GIT")
    if env:
        return env
    g = shutil.which("git")
    if g:
        return g
    if os.name == "nt":
        repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        roots = [os.environ.get(v) for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
        cands = [os.path.join(r, *p) for r in roots if r for p in (("Git", "cmd", "git.exe"),
                                                                  ("Programs", "Git", "cmd", "git.exe"))]
        cands.append(os.path.join(os.path.dirname(repo), "mingit", "cmd", "git.exe"))   # a MinGit next to the repo
        for c in cands:
            if os.path.isfile(c):
                return c
    return None


GIT_MISSING = ("git was not found (it is not on PATH): put the folder holding git.exe on PATH (for a portable MinGit "
               "its cmd folder), or set TAHOE_GIT to git.exe")


def git_out(git, repo, *args, timeout=60):
    """stdout of `git -C repo ARGS` (decoded as UTF-8, as git writes it), or None when git is None, cannot run, or
    fails."""
    if not git:
        return None
    try:
        r = subprocess.run([git, "-C", repo, *args], capture_output=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


# ----------------------------------------------------------------------------- processes and lock files
def proc_start(pid):
    """The start time (epoch seconds) of process pid, where it can be told (psutil, Linux /proc, Windows); else
    None."""
    try:
        import psutil
        return float(psutil.Process(pid).create_time())
    except Exception:  # noqa: BLE001  (not installed, no such process, no access)
        pass
    if sys.platform.startswith("linux"):
        try:
            with open(f"/proc/{pid}/stat", encoding="utf-8") as fh:
                ticks = int(fh.read().rsplit(")", 1)[1].split()[19])
            with open("/proc/stat", encoding="utf-8") as fh:
                btime = next(int(x.split()[1]) for x in fh if x.startswith("btime"))
            return round(btime + ticks / os.sysconf("SC_CLK_TCK"), 2)
        except (OSError, ValueError, IndexError, StopIteration):
            return None
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.OpenProcess.restype = wintypes.HANDLE
            k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
            k32.CloseHandle.argtypes = [wintypes.HANDLE]
            h = k32.OpenProcess(0x1000, False, pid)                     # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return None
            try:
                ft = [wintypes.FILETIME() for _ in range(4)]
                if not k32.GetProcessTimes(h, *(ctypes.byref(f) for f in ft)):
                    return None
                t = (ft[0].dwHighDateTime << 32) | ft[0].dwLowDateTime    # 100-ns ticks since 1601
                return round(t / 1e7 - 11644473600.0, 2)
            finally:
                k32.CloseHandle(h)
        except Exception:  # noqa: BLE001
            return None
    return None


def pid_alive(pid):
    """False when process pid is certainly gone (POSIX: kill 0; Windows: OpenProcess / GetExitCodeProcess, or
    psutil when installed); True when it runs or cannot be told."""
    if pid <= 0:
        return False
    if os.name == "posix":
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except OSError:                                 # PermissionError: it exists (another user's)
            return True
    try:
        import psutil
        return bool(psutil.pid_exists(pid))
    except ImportError:
        pass
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        h = k32.OpenProcess(0x1000, False, pid)                         # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ctypes.get_last_error() == 5                         # ERROR_ACCESS_DENIED: it exists
        try:
            code = wintypes.DWORD()
            if not k32.GetExitCodeProcess(h, ctypes.byref(code)):
                return True
            return code.value == 259                                    # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    except Exception:  # noqa: BLE001  (cannot tell: assume it runs; the message names the lock file)
        return True


def _same_process(pid, t0):
    """False when pid now belongs to a process that started at another time than t0 (both known)."""
    t1 = proc_start(pid)
    return not (isinstance(t0, (int, float)) and t1 is not None and abs(t1 - t0) > 2.0)


def lock_state(path):
    """(alive, description) of a lock file (OUT/.pipeline.lock): alive unless its process - and
    every worker process it lists under "children" - is certainly gone (or its pid now belongs to a younger
    process)."""
    try:
        with open(path, encoding="utf-8") as fh:
            rec = json.load(fh)
        pid = int(rec.get("pid"))
    except (OSError, ValueError, TypeError, AttributeError):
        return False, "unreadable lock"
    host = rec.get("host")
    who = f"pid {pid}" + (f" on {host}" if host else "") + (f", started {rec['started']}" if rec.get("started") else "")
    if host and host != socket.gethostname():
        return True, who + " (another computer: its process cannot be checked from here)"
    if pid != os.getpid() and pid_alive(pid):
        if _same_process(pid, rec.get("process_start")):
            return True, who
        who += " (that pid is now another process)"
    kids = []
    for c in rec.get("children") or []:
        try:
            cp = int(c.get("pid"))
        except (TypeError, ValueError, AttributeError):
            continue
        if cp != os.getpid() and pid_alive(cp) and _same_process(cp, c.get("process_start")):
            kids.append(str(cp))
    if kids:
        return True, (who + f"; it has ended, but its worker process(es) {', '.join(kids)} still run: stop them "
                      "first (" + " and ".join(("taskkill /T /F /PID " if os.name == "nt" else "kill ") + k
                                               for k in kids) + ")")
    return False, who


PIPELINE_LOCK = ".pipeline.lock"           # in OUT, while a pipeline command (run or a stage) computes there
_HELD = []                                 # the PipelineLock(s) this process holds (note_children adds to them)


class PipelineLock:
    """OUT/.pipeline.lock: one computing pipeline command per output folder at a time. It holds the pid, the host,
    the start time and the command, and the build's worker processes (note_children): a second command refuses while
    the first - or a worker of it that an abrupt end left running - is alive. A stale lock is removed."""

    def __init__(self, out, command=""):
        self.path = os.path.join(out, PIPELINE_LOCK)
        self.rec = {"pid": os.getpid(), "host": socket.gethostname(),
                    "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "process_start": proc_start(os.getpid()),
                    "command": command}
        self.held = False

    def acquire(self):
        """(True, '') or (False, a description of the command holding the lock)."""
        for _ in range(2):
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                alive, who = lock_state(self.path)
                if alive:
                    return False, who
                try:
                    os.remove(self.path)                # stale: its process (and its workers) are gone
                except OSError:
                    pass
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(self.rec, fh)
            self.held = True
            _HELD.append(self)
            return True, ""
        return False, f"cannot create {self.path}"

    def add_children(self, pids):
        if not self.held:
            return
        kids = {c["pid"]: c for c in self.rec.get("children", [])}
        for p in pids:
            kids.setdefault(int(p), {"pid": int(p), "process_start": proc_start(int(p))})
        self.rec["children"] = list(kids.values())
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(self.rec, fh)

    def release(self):
        if self.held:
            try:
                os.remove(self.path)
            except OSError:
                pass
            self.held = False
            if self in _HELD:
                _HELD.remove(self)


def note_children(pids):
    """The build's worker processes, recorded in the pipeline lock this process holds."""
    for lk in list(_HELD):
        try:
            lk.add_children(pids)
        except OSError:
            pass
