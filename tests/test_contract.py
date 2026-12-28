#!/usr/bin/env python3
"""test_contract.py - the checks of the contract (version 2.0.0, plan/spec/01-contract.md section 11).

    python3 tests/test_contract.py --static            checks that need no run
    python3 tests/test_contract.py --out OUT           static checks and the checks of a finished run in OUT
    python3 tests/test_contract.py                     static checks, then a fresh fixture run (synthetic data,
                                                       seed 0) in --workdir and the checks of that run
    python3 tests/test_contract.py --only NAME[,NAME]  only these checks

Statuses: PASS, FAIL, SKIP (reason given), LEGACY (a strict check applied to a module or file of a package that has
not landed: counted, FAIL in integration mode, TAHOEMAP_INTEGRATION=1). Every check prints its counts. The test
runner (tests/run_tests.py) discovers TEST and calls run(ctx) on its fixture run. Exit code 1 when any check fails.
"""

import argparse
import ast
import contextlib
import fnmatch
import glob
import hashlib
import importlib
import importlib.util
import inspect
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import tracemalloc
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PKG = os.path.join(REPO, "tahoemap")
if REPO not in sys.path:
    sys.path.insert(0, REPO)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from tahoemap import common, flags, keys, schema, xref_registry  # noqa: E402

TEST = {"package": "contract", "kind": "output", "required": "land"}
STATUSES = ("PASS", "FAIL", "SKIP", "WARN", "LEGACY", "RETIRED", "RETIRED_PENDING")
EXPECTED_STAGES = ["build", "effects", "tensor", "tables", "embed", "relations", "graph", "comparisons", "reference",
                   "xref", "validate", "vault", "map", "explorer"]

# The model-name check (8.5 step 4). Every hit is judged: the dataset column name 'gpt-notes-approval' is allowed
# where code names it to leave it out; this list itself is allowed in this file.
MODEL_NAME_PATTERNS = (r"\bclaude\b", r"\bopus\b", r"\bsonnet\b", r"\bhaiku\b", r"\bgpt-", r"\bfable\b",
                       r"\banthropic\b", r"\bopenai\b")
MODEL_NAME_ALLOWED = ("gpt-notes-approval",)
# D3: the API client package of the review layer and its key variables
API_CLIENT_PATTERNS = (r"^\s*(import|from)\s+anthropic\b", r"^anthropic\b", r"\bANTHROPIC_API_KEYS?\b")

# D1 (1.8): (brief name, stage, unit, twin_of); a unit "path:column" is a column of a table.
TWIN_NAMES = (
    ("R_W0", "tensor", "tensor/R_W0.npy", "tensor/R.npy"),
    ("DDL_lfc_W0", "tensor", "tensor/DDL_lfc_W0.npy", "tensor/DDL_lfc.npy"),
    ("DD_lfc_W0", "effects", "atlas/effects/DD_lfc_W0.npy", "atlas/effects/DD_lfc.npy"),
    ("z_unscaled", "effects", "atlas/effects/Z_unscaled.npy", "atlas/effects/Z.npy"),
    ("z_unscaled", "effects", "atlas/effects/DD_z_unscaled.npy", "atlas/effects/DD_z.npy"),
    ("z_unscaled", "tensor", "tensor/DDL_z_unscaled.npy", "tensor/DDL_z.npy"),
    ("call_unscaled", "effects", "atlas/effects/DD_call_unscaled.npy", "atlas/effects/DD_call.npy"),
    ("q unscaled", "effects", "atlas/effects/DD_log10_qup_unscaled.npy", "atlas/effects/DD_log10_qup.npy"),
    ("q unscaled", "effects", "atlas/effects/DD_log10_qdn_unscaled.npy", "atlas/effects/DD_log10_qdn.npy"),
    ("q unscaled", "effects", "atlas/effects/DD_qup_unscaled.npy", "atlas/effects/DD_qup.npy"),
    ("q unscaled", "effects", "atlas/effects/DD_qdn_unscaled.npy", "atlas/effects/DD_qdn.npy"),
    ("response_uncorrected", "comparisons", "comparisons/gene_line/resp_mean_uncorrected.npy",
     "comparisons/gene_line/resp_mean.npy"),
    ("abundance_uncorrected", "effects", "atlas/effects/DD_A_uncorrected.npy", "atlas/effects/DD_A.npy"),
    ("abundance z uncorrected", "effects", "atlas/effects/zA_uncorrected.npy", "atlas/effects/zA.npy"),
    ("abundance z uncorrected", "effects", "atlas/effects/DD_Az_uncorrected.npy", "atlas/effects/DD_Az.npy"),
    ("diff_uncorrected", "comparisons", "comparisons/set_tests_response.parquet:D_uncorrected", "D"),
    ("unadjusted twins", "comparisons", "comparisons/level_pairs.parquet:r_unadjusted", "r"),
    ("unadjusted twins", "comparisons", "comparisons/level_pairs.parquet:log10_p_unadjusted", "log10_p"),
    ("rz / R_raw", "tensor", "tensor/DDL_lfc_raw.npy", "tensor/DDL_lfc_W0.npy"),
)

# str(inspect.signature(f)) of every public function of the contract API (section 3), pinned.
SIGNATURES = {
    'common.active_stages': '() -> list[str]',
    'common.stage_dir': '(out: str, stage: str) -> str',
    'common.is_converted': '(module) -> bool',
    'common.clear_stamps_from': '(out: str, stage: str) -> None',
    'common.dims_of': '(out: str) -> tahoemap.common.Dims',
    'common.dims_from_build': '(out: str) -> tahoemap.common.Dims | None',
    'common.vehicle_rule': '(option: str | None) -> tahoemap.common.VehicleRule',
    'common.is_vehicle': '(labels, rule: tahoemap.common.VehicleRule) -> numpy.ndarray',
    'common.vehicle_record': '(labels, rule: tahoemap.common.VehicleRule) -> dict',
    'common.chunk_size':
        '(memory_gb: float, bytes_per_unit: int, n_units: int, fixed_gb: float = 0.0, share: float = 0.5, '
        'floor: int = 1) -> int',
    'common.mem_need': '(stage: str, dims: tahoemap.common.Dims, opts) -> tahoemap.common.Need | None',
    'common.disk_need': '(stages: list[str], dims: tahoemap.common.Dims, opts) -> dict',
    'common.free_disk_bytes': '(path: str) -> int',
    'common.memory_gb_default': '() -> float',
    'common.peak_rss_mb': '() -> float | None',
    'common.write_json': '(obj, path: str) -> None',
    'common.read_json': '(path: str, default=None)',
    'common.in_use_text': "(path, cause=None, verb='replace') -> str",
    'common.close_memmap': '(arr) -> None',
    'common.open_array': '(out: str, rel: str, shape: tuple, dtype, blocks: bool = False)',
    'common.write_array': '(arr, out: str, rel: str) -> None',
    'common.write_table': '(df, out: str, rel: str, row_group_rows: int | None = None) -> None',
    'common.read_rows':
        '(out: str, rel: str, columns: list[str] | None = None, key_range: tuple[int, int] | None = None, '
        'keys=None) -> pandas.DataFrame',
    'common.safe_filename': '(name: str, max_len: int = 80) -> str',
    'common.unique_names': '(titles: list[str], keys: list[str]) -> list[str]',
    'common.stamp_stage':
        '(out: str, stage: str, version: int, info: dict | None = None, *, options: dict | None = None, '
        'vehicle: dict | None = None, minutes: float | None = None) -> None',
    'common.log10_p_from_z': "(z: numpy.ndarray, sided: str = 'two') -> numpy.ndarray",
    'common.bh_log10': '(log10_p: numpy.ndarray) -> numpy.ndarray',
    'common.bh_bytes': "(n_tests: int, dtype=<class 'numpy.float64'>) -> int",
    'common.q_from_log10': "(log10_q: numpy.ndarray, dtype=<class 'numpy.float32'>) -> numpy.ndarray",
    'common.fmt_q': "(q=None, fmt='{:.0e}', log10_q=None) -> str",
    'common.fmt_num': '(x, digits: int = 6) -> str',
    'common.cap_rows': '(n_rows: int, n: int | None) -> numpy.ndarray',
    'common.k_of_n': '(k: int, n: int, path: str | None = None) -> str',
    'common.parameters': '(out: str, stage: str) -> dict',
    'common.stage_records': '(stage: str) -> dict',
    'common.Dims': '(G: int, N: int, L: int, D: int, DR: int, P: int, NP: int, VP: int, K: int = 64) -> None',
    'common.VehicleRule': '(kind: str, value: str) -> None',
    'common.Need':
        '(stage: str, mem_holds: dict, disk_bytes: dict, tmp_bytes: dict, notes: list, '
        'disk_bound: dict = <factory>) -> None',
    'common.PartWriter': '(out: str, rel: str, key: str)',
    'keys.mix64': '(x: numpy.ndarray) -> numpy.ndarray',
    'keys.value_codes': '(x: numpy.ndarray) -> numpy.ndarray',
    'keys.profile_fingerprints': '(counts: numpy.ndarray, n_cells: numpy.ndarray) -> numpy.ndarray',
    'keys.entity_digests':
        '(pf: numpy.ndarray, group: numpy.ndarray, n_groups: int, consts: tuple[int, int]) -> numpy.ndarray',
    'keys.digest_ranks': '(digests) -> numpy.ndarray',
    'keys.sort_with_ties':
        '(cols: list[numpy.ndarray], descending: list[bool], '
        'within: numpy.ndarray | None = None) -> tuple[numpy.ndarray, numpy.ndarray, numpy.ndarray]',
    'keys.gene_keys': '(reads_total, data_digest, token_id, symbol, ensembl_id) -> pandas.DataFrame',
    'keys.line_keys': '(reads_total, data_digest, cell_line_id, no_line_id, n_cells=None) -> pandas.DataFrame',
    'keys.plate_ranks': '(reads_total, data_digest, plate_label) -> pandas.DataFrame',
    'keys.well_keys': '(plate, slot, reads_total, data_digest, sample, plate_tie_size=None) -> pandas.DataFrame',
    'keys.drug_keys': '(reads_total, data_digest, drug, is_vehicle) -> pandas.DataFrame',
    'keys.dd_keys':
        '(drug_rank, conc, reads_total, data_digest, drug, dose, unit, is_vehicle, '
        'drug_tie_first=None) -> pandas.DataFrame',
    'keys.vp_keys': '(plate, conc, dose, n_drug_wells, plate_tie_size=None) -> pandas.DataFrame',
    'keys.tie_rep': '(out: str, entity: str) -> numpy.ndarray',
    'keys.compound_halves': '(n_drugs: int, drug_tie_first: numpy.ndarray) -> numpy.ndarray',
    'keys.label_free_seed': '(purpose: str, *parts) -> int',
    'keys.top_k':
        '(values: numpy.ndarray, k: int, key: numpy.ndarray, '
        'descending: bool = True) -> tuple[numpy.ndarray, int, int]',
    'keys.write': '(out: str, entity: str, df: pandas.DataFrame) -> None',
    'keys.read': '(out: str, entity: str, columns: list[str] | None = None) -> pandas.DataFrame',
    'schema.load': '() -> tahoemap.schema.Schema',
    'schema.spec_for': '(rel: str, specs=None)',
    'schema.specs_for_stage': '(stage: str) -> list',
    'schema.validate_frame': '(df, spec: tahoemap.schema.FileSpec) -> list[str]',
    'schema.validate_array': '(arr, spec: tahoemap.schema.FileSpec, dims) -> list[str]',
    'schema.readme': '(stage: str) -> str',
    'schema.param': '(name: str)',
    'schema.parameters_record': '(stage: str) -> dict',
    'schema.ft_columns': '(rel: str) -> dict[str, str]',
    'schema.axis_size': '(out: str, name: str) -> int | None',
    'schema.legacy_modules': '() -> set[str]',
    'schema.landed_packages': '() -> set[str]',
    'flags.registry': '() -> dict',
    'flags.entry': '(flag_id: str) -> tahoemap.flags.FlagEntry',
    'flags.ids': '(stage: str | None = None, level: tuple | None = None, source: str | None = None) -> list[str]',
    'flags.configure': '(opts) -> None',
    'flags.mode': '() -> str',
    'flags.thresholds_mode': '() -> str',
    'flags.threshold': '(flag_id: str, name: str) -> float',
    'flags.thresholds_in_effect': '(stage: str) -> dict',
    'flags.mask': '(flag_id: str, computed, evaluated=None) -> numpy.ndarray',
    'flags.write': '(out: str, flag_id: str, computed, fields: dict | None = None, evaluated=None) -> numpy.ndarray',
    'flags.read_mask': '(out: str, flag_id: str) -> numpy.ndarray',
    'flags.read_set': '(out: str, flag_id: str, columns=None)',
    'flags.ids_column': '(masks: dict) -> numpy.ndarray',
    'flags.render': '(flag_id: str, values: Mapping) -> str',
    'flags.doc_markdown': '(part: str) -> str',
    'xref_registry.parts': '() -> dict',
    'xref_registry.uses': '() -> list',
    'xref_registry.label_rules': '() -> dict',
    'xref_registry.check_numeric_tree': '(root: str | None = None) -> list[str]',
    'xref_registry.read': '(out: str, rel: str, consumer, columns=None)',
    'xref_registry.scan_module_source': "(src: str, module: str, rel: str = '<source>') -> list[str]",
    'cli.make_parser': '()',
    'cli.result_options': '() -> dict',
    'cli.recorded_options': '() -> dict',
    'cli.stage_version': '(stage)',
    'cli.stage_state': '(a, stage, assets=True)',
    'cli.plan': '(a, start=None, stop=None, redo=False, skip=())',
    'cli.preflight': '(a, stages: list) -> list',
    'cli.run_stage': '(stage, a)',
    'cli.main': '(argv=None)',
    'cli.duplicate': '(src, dest, repo=None)',
    'cli.explorer_status': '(out)',
    'cli._inside': "(a, b, P=<module 'posixpath' (frozen)>)",
}
SIGNATURE_NAMES = {"common": ("CONTRACT", "STAGES", "NUMERIC_STAGES", "XREF_STAGES", "SURFACE_STAGES", "STAGE_DIRS",
                              "STAGE_READS", "LEGACY_STAGES", "VEHICLE_PREFIX", "INTERPRETER_GB", "TEST_CHUNKS_ENV",
                              "CITATION", "REAL_DIMS", "BANNED_WORDS", "SWAP_STAGES", "VehicleError", "FileInUse",
                              "BlockWriter", "GIT_MISSING", "PIPELINE_LOCK", "DEPRECATED", "BH_BLOCK"),
                   "keys": ("KEY_FILES", "KeysMissing", "DigestAccumulator", "C_PROF", "C_CELLS", "C_TOK_A",
                            "C_TOK_B", "C_PLATE", "C_LINE", "C_WELL", "C_DRUG", "C_DD"),
                   "schema": ("ROLES", "FLAG_ROLES", "DTYPES", "KINDS", "AXES", "KEY_ENTITY", "SchemaError",
                              "FileSpec", "Col", "Axis", "Entity", "Option", "Param", "Command", "PairRule"),
                   "flags": ("REGISTRY_FILE", "PARTS_DIR", "FlagEntry", "FLAG_FUNCTIONS", "RegistryError"),
                   "xref_registry": ("XrefPart", "XrefUse", "LabelRule", "NUMERIC_MODULES", "NON_NUMERIC_MODULES",
                                     "XREF_DATA_FILES", "XREF_SOURCE_COLUMNS", "UnregisteredRead", "XREF_NAMES",
                                     "XREF_NAME_USES"),
                   "cli": ("STAGE_MODULE", "LOOKUPS", "EXTRA_COMMANDS", "LEGACY_OPTIONS", "GLOBAL_OPTIONS",
                           "RESULT_OPTIONS", "RECORDED_OPTIONS", "LOOKUP_DONE", "HARDLINK_DIRS")}

# 7.4 and 7.3: files and their owner packages (fnmatch patterns, first match wins).
OWNERS = (
    (".gitattributes", "contract"), (".gitignore", "contract"), ("requirements.txt", "contract"), ("tahoe", "contract"),
    ("tahoemap/__init__.py", "contract"), ("tahoemap/__main__.py", "contract"), ("tahoemap/common.py", "contract"),
    ("tahoemap/cli.py", "contract"), ("tahoemap/flags.py", "contract"), ("tahoemap/data/flags_registry.json",
                                                                         "contract"),
    ("tahoemap/schema.py", "contract"), ("tahoemap/schema_parts/__init__.py", "contract"),
    ("tahoemap/keys.py", "contract"), ("tahoemap/xref_registry.py", "contract"), ("tests/test_contract.py", "contract"),
    ("docs/flags.md", "contract"), ("docs/contract.md", "contract"),
    ("README.md", "docs"), ("docs/DESIGN.md", "docs"), ("docs/method.md", "docs"), ("docs/quick-start.md", "docs"),
    ("docs/review.md", "docs"), ("docs/DESIGN-review-and-physics.md", "docs"), ("docs/direction.md", "comparisons"),
    ("docs/explorer-data.md", "explorer-data"), ("docs/explorer.md", "explorer-app"),
    ("docs/vector-space-and-nodal-map.md", "space"),
    ("tahoemap/PORT_MANIFEST.tsv", "core"), ("tools/port_from_old.py", "core"), ("tahoemap/atlas_core.py", "core"),
    ("tahoemap/stream.py", "core"), ("tahoemap/tlib.py", "core"), ("tahoemap/tensor.py", "core"),
    ("tahoemap/tables.py", "tables"), ("tahoemap/reference.py", "reference"), ("tahoemap/embed.py", "space"),
    ("tahoemap/relations.py", "space"), ("tahoemap/graph.py", "space"), ("tahoemap/mechanisms.py", "xref"),
    ("tahoemap/data/control_sets.json", "xref"), ("tahoemap/data/drug_classes.json", "xref"),
    ("tahoemap/validate.py", "validate-genotype"), ("tahoemap/vault.py", "vault"), ("tahoemap/vault_seed/*", "vault"),
    ("tahoemap/review/__init__.py", "vault"), ("tahoemap/review/tools.py", "vault"),
    ("tahoemap/review/verify.py", "vault"), ("tahoemap/review/*", "surfaces-base"),
    ("tahoemap/html_map.py", "map"), ("tahoemap/query.py", "lookups"), ("tahoemap/explorer.py", "explorer-data"),
    ("tahoemap/export.py", "explorer-data"), ("tahoemap/links.py", "explorer-data"),
    ("tahoemap/tsf_reader.py", "explorer-data"), ("tahoemap/direction.py", "explorer-data"),
    ("tahoemap/direction_view.py", "explorer-data"), ("tahoemap/explorer_app/*", "explorer-app"),
    ("tests/test_port.py", "core"), ("tests/test_review.py", "surfaces-base"), ("tests/test_direction.py",
                                                                                 "comparisons"),
    ("tests/fixtures/direction_v*_seed0.tsv", "comparisons"), ("tests/test_tables_rules.py", "tables"),
    ("tests/test_relations_rules.py", "space"), ("tests/test_validate_rules.py", "validate-genotype"),
    ("tests/test_mechanisms.py", "xref"),
    ("tests/__init__.py", "harness"), ("tests/checks.py", "harness"), ("tests/run_tests.py", "harness"),
    ("tests/pipeline_with_fixtures.py", "harness"), ("tests/make_synthetic_tahoe.py", "harness"),
    ("tests/tahoe_meta_snapshot.py", "harness"), ("tests/test_fix_back.py", "harness"),
    ("tests/test_surfaces.py", "harness"), ("tests/test_explorer.py", "harness"),
    ("tests/test_explorer_browser.py", "harness"), ("tests/test_export.py", "harness"),
    ("tests/test_windows.py", "harness"), ("tests/fixtures/reference_cache/*", "harness"),
)
# D3 (1.10): paths that must be gone once their owner has landed (the owner of tahoemap/review/ as a folder: vault)
DELETED = (("tahoemap/review", "vault"), ("tahoemap/vault_seed", "vault"), ("tests/test_review.py", "surfaces-base"),
           ("docs/review.md", "docs"))
REVIEW_OPTIONS = ("--kinds", "--only", "--limit", "--max-usd", "--per-entity-usd", "--no-cap", "--concurrency",
                  "--model", "--effort", "--verify", "--web", "--no-web", "--web-max-uses", "--keys-file",
                  "--no-prompt", "--dry-run", "--fake", "--retry-failed", "--recheck", "--tables")
# files a test runner writes into OUT itself (not the contract or a stage)
RUNNER_FILES = ("pipeline_console.log",)
FT_FORBIDDEN = ("has_artifact", "ARTIFACT_FLAGS", "CAVEAT_FLAGS", "cap_keep", "marked_names")
FT_THRESHOLD_CALLS = ("threshold", "thresholds_in_effect", "configure")
FT_UNIT_CALLS = ("read_mask", "read_set", "mask", "ids_column")
# cli's call of flags.configure (4.7); schema.readme writes the thresholds in effect into the README section that
# is flag text (5.8); common.stage_records returns the info.json records of 3.1.10 (parameters, flag_thresholds)
FT_ALLOW = {"tahoemap.cli._run_converted", "tahoemap.schema.readme", "tahoemap.common.stage_records"}
SURFACE_MODULES = ("surfaces", "vault", "html_map", "query", "explorer")


# ----------------------------------------------------------------------------- results
class Results:
    """Collects (check, status, detail, seconds)."""

    def __init__(self, integration=False, stream=None):
        self.rows = []
        self.integration = integration
        self.stream = stream

    def add(self, name, status, detail):
        if status not in STATUSES:
            status, detail = "FAIL", f"unknown status {status!r}: {detail}"
        if self.integration and status == "LEGACY":
            status, detail = "FAIL", "LEGACY in integration mode: " + detail
        self.rows.append((name, status, str(detail)))
        if self.stream is not None:
            print(f"  [{status}] test_contract::{name} -- {str(detail)[:2000]}", file=self.stream, flush=True)

    def run(self, name, fn, *args):
        t0 = time.time()
        try:
            res = fn(*args)
        except Exception as e:  # noqa: BLE001 - every exception is a FAIL of its check
            import traceback
            tb = "".join(traceback.format_exception(type(e), e, e.__traceback__)[-15:])
            self.add(name, "FAIL", f"{type(e).__name__}: {e}\n{tb}")
            return
        status, detail = res
        self.add(name, status, f"{detail} ({time.time() - t0:.1f} s)")

    def counts(self):
        c = {s: 0 for s in STATUSES}
        for _, s, _ in self.rows:
            c[s] += 1
        return c


def counts_text(c):
    return ", ".join(f"{k} {v}" for k, v in c.items() if v)


def verdict(problems, legacy=(), skip=None, counted=""):
    """(status, detail) from problems (FAIL), legacy hits (LEGACY) and a skip reason."""
    if problems:
        return "FAIL", f"{len(problems)} problem(s){counted}: " + "; ".join(map(str, problems[:12]))
    if legacy:
        return "LEGACY", f"{len(legacy)} hit(s) in legacy code{counted}: " + "; ".join(map(str, legacy[:8]))
    if skip:
        return "SKIP", skip
    return "PASS", f"0 problems{counted}"


# ----------------------------------------------------------------------------- tree helpers
def tracked_files():
    try:
        r = subprocess.run(["git", "-C", REPO, "ls-files"], capture_output=True, text=True, check=True)
        files = [f for f in r.stdout.splitlines() if f]
    except (OSError, subprocess.CalledProcessError):
        files = []
        for dp, dirs, fs in os.walk(REPO):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
            files += [os.path.relpath(os.path.join(dp, f), REPO).replace(os.sep, "/") for f in fs]
    extra = ["tests/test_contract.py", "tahoemap/schema_parts/contract.py"]
    return sorted({f for f in files + extra if os.path.isfile(os.path.join(REPO, f)) and not f.startswith("plan/")})


def owner_of(rel):
    m = re.match(r"tahoemap/schema_parts/([a-z0-9_]+)\.py$", rel)
    if m and m.group(1) != "__init__":
        return m.group(1).replace("_", "-")
    m = re.match(r"(?:tests/retire|tahoemap/data/flags|docs/flags)/([a-z0-9_-]+)\.(?:txt|json|md)$", rel)
    if m:
        return m.group(1).replace("_", "-")
    for pat, owner in OWNERS:
        if fnmatch.fnmatchcase(rel, pat):
            return owner
    return None


def landed():
    return schema.landed_packages()


def strict_file(rel, landed_set=None):
    """True when the file's owner package has landed (or the file has no owner of the e1e107c list)."""
    o = owner_of(rel)
    landed_set = landed() if landed_set is None else landed_set
    return o is None or o in landed_set


def module_files():
    """[(module name, path, converted)] of every module under tahoemap/ (packages: each file)."""
    res = []
    for dp, dirs, fs in os.walk(PKG):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for f in sorted(fs):
            if not f.endswith(".py"):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, REPO)[:-3].replace(os.sep, ".")
            name = rel[:-9] if rel.endswith(".__init__") else rel
            conv = common._static_contract(p) == common.CONTRACT or name.startswith("tahoemap.schema_parts")
            res.append((name, p, conv))
    return res


def legacy_named():
    try:
        return set(schema.legacy_modules())
    except Exception:  # noqa: BLE001
        return set()


def parse(path):
    with open(path, encoding="utf-8") as fh:
        return ast.parse(fh.read(), filename=path)


def docstring_ids(tree):
    ids = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            b = getattr(n, "body", [])
            if b and isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) \
                    and isinstance(b[0].value.value, str):
                ids.add(id(b[0].value))
    return ids


def enclosing(tree, modname):
    """{id(node): qualname of the innermost enclosing function or class ('' at module level)}."""
    res = {}

    def walk(node, qual):
        for ch in ast.iter_child_nodes(node):
            q = qual
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                q = f"{qual}.{ch.name}" if qual else f"{modname}.{ch.name}"
            res[id(ch)] = q
            walk(ch, q)
    walk(tree, "")
    return res


def top_def_names(tree):
    """{id(node): module-level name it defines} for every node inside a module-level def, class or assignment."""
    res = {}
    for st in tree.body:
        names = []
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names = [st.name]
        elif isinstance(st, ast.Assign):
            names = [t.id for t in st.targets if isinstance(t, ast.Name)]
        elif isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
            names = [st.target.id]
        for n in ast.walk(st):
            if names:
                res[id(n)] = names[0]
    return res


def module_dict_keys(tree, name):
    """Keys of a module-level dict literal assigned to `name` (DEPRECATED), else set()."""
    for st in tree.body:
        if isinstance(st, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in st.targets) \
                and isinstance(st.value, ast.Dict):
            return {k.value for k in st.value.keys if isinstance(k, ast.Constant)}
    return set()


def module_tuple(tree, name):
    for st in tree.body:
        if isinstance(st, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in st.targets):
            try:
                return tuple(ast.literal_eval(st.value))
            except ValueError:
                return ()
    return ()


def string_constants(tree, skip_docstrings=True):
    """[(lineno, text)] of the string constants of a module (f-string parts included)."""
    ds = docstring_ids(tree) if skip_docstrings else set()
    res = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in ds:
            res.append((getattr(n, "lineno", 0), n.value))
    return res


def package_of(modname, path):
    return modname if os.path.basename(path) == "__init__.py" else modname.rsplit(".", 1)[0]


def resolve_from(node, package):
    """The absolute module name of an ImportFrom (relative levels resolved against the importing package)."""
    if not node.level:
        return node.module or ""
    parts = package.split(".")
    parts = parts[:len(parts) - (node.level - 1)]
    return ".".join(parts + ([node.module] if node.module else []))


FLAGS_MODULE_NAMES = ("tahoemap.flags", ".flags")
IMPORT_FUNCS = ("import_module", "importlib.import_module", "__import__")


def dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return ""


def _const_str(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


class FlagsRefs:
    """Every spelling by which a module reaches tahoemap.flags (4.7): imports and their aliases, `import tahoemap as
    T; T.flags`, importlib.import_module / __import__ / sys.modules with a literal, names assigned from any of these;
    and the names bound from a registry() or entry() result (for `.thresholds`)."""

    def __init__(self, tree, package):
        self.mods, self.funcs, self.pkgs, self.tainted = {"tahoemap.flags"}, {}, set(), set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    if a.name == "tahoemap.flags":
                        self.mods.add(a.asname or "tahoemap.flags")
                    elif a.name == "tahoemap" or a.name.startswith("tahoemap."):
                        self.pkgs.add(a.asname or "tahoemap")
            elif isinstance(n, ast.ImportFrom):
                base = resolve_from(n, package)
                if base == "tahoemap":
                    for a in n.names:
                        if a.name == "flags":
                            self.mods.add(a.asname or "flags")
                elif base == "tahoemap.flags":
                    for a in n.names:
                        if a.name == "*":
                            for f in FT_THRESHOLD_CALLS + FT_UNIT_CALLS + ("registry", "entry"):
                                self.funcs.setdefault(f, f)
                        else:
                            self.funcs[a.asname or a.name] = a.name
        self.mods |= {f"{p}.flags" for p in self.pkgs}
        for _ in range(6):                 # names assigned from a flags spelling, to a fixpoint
            before = (len(self.mods), len(self.funcs), len(self.tainted))
            for n in ast.walk(tree):
                for tgt, val in _bindings(n):
                    names = [t.id for t in ast.walk(tgt) if isinstance(t, ast.Name)]
                    if isinstance(tgt, ast.Name) and self.is_flags(val):
                        self.mods.add(tgt.id)
                    elif isinstance(tgt, ast.Name) and self.attr_of(val):
                        self.funcs[tgt.id] = self.attr_of(val)
                    if self.from_registry(val):
                        self.tainted.update(names)
            if (len(self.mods), len(self.funcs), len(self.tainted)) == before:
                break

    def is_flags(self, node):
        """True when the expression is the module tahoemap.flags."""
        d = dotted(node)
        if d and d in self.mods:
            return True
        if isinstance(node, ast.Call) and node.args and dotted(node.func) in IMPORT_FUNCS:
            lit = _const_str(node.args[0])
            if lit in FLAGS_MODULE_NAMES:
                return dotted(node.func) != "__import__" or lit == ".flags" or any(
                    k.arg == "fromlist" for k in node.keywords) or len(node.args) >= 4
        if isinstance(node, ast.Attribute) and node.attr == "flags" and isinstance(node.value, ast.Call) \
                and dotted(node.value.func) == "__import__" and node.value.args \
                and (_const_str(node.value.args[0]) or "").startswith("tahoemap"):
            return True
        if isinstance(node, ast.Subscript) and _const_str(node.slice) == "tahoemap.flags" \
                and dotted(node.value) == "sys.modules":
            return True
        return False

    def attr_of(self, node):
        """The flags attribute an expression reaches (called or not), else ''."""
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in self.funcs:
            return self.funcs[node.id]
        if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load) and self.is_flags(node.value):
            return node.attr
        if isinstance(node, ast.Call) and dotted(node.func) == "getattr" and len(node.args) >= 2 \
                and self.is_flags(node.args[0]) and _const_str(node.args[1]):
            return node.args[1].value
        if isinstance(node, ast.Subscript) and _const_str(node.slice):
            v = node.value
            if (isinstance(v, ast.Attribute) and v.attr == "__dict__" and self.is_flags(v.value)) or (
                    isinstance(v, ast.Call) and dotted(v.func) == "vars" and v.args and self.is_flags(v.args[0])):
                return node.slice.value
        return ""

    def from_registry(self, node):
        """True when the expression holds a registry() / entry() result of flags or a name bound from one."""
        for c in ast.walk(node):
            if isinstance(c, ast.Call) and self.attr_of(c.func) in ("registry", "entry"):
                return True
            if isinstance(c, ast.Name) and c.id in self.tainted:
                return True
        return False


def _bindings(n):
    """[(target, value)] a node binds: assignments, for loops, comprehensions, with items, walrus."""
    if isinstance(n, ast.Assign):
        return [(t, n.value) for t in n.targets]
    if isinstance(n, (ast.AnnAssign, ast.AugAssign)) and n.value is not None:
        return [(n.target, n.value)]
    if isinstance(n, ast.NamedExpr):
        return [(n.target, n.value)]
    if isinstance(n, (ast.For, ast.AsyncFor, ast.comprehension)):
        return [(n.target, n.iter)]
    if isinstance(n, ast.withitem) and n.optional_vars is not None:
        return [(n.optional_vars, n.context_expr)]
    return []


def _parents(tree):
    res = {}
    for n in ast.walk(tree):
        for ch in ast.iter_child_nodes(n):
            res[id(ch)] = n
    return res


def _into_record(node, parents):
    """True when a value goes straight into the 'flag_thresholds' record (3.1.10): a dict literal value under that
    key, the value assigned to x['flag_thresholds'], or the keyword argument flag_thresholds=."""
    par = parents.get(id(node))
    if isinstance(par, ast.Dict):
        for k, v in zip(par.keys, par.values):
            if v is node:
                return _const_str(k) == "flag_thresholds"
    if isinstance(par, ast.Assign) and par.value is node:
        return all(isinstance(t, ast.Subscript) and _const_str(t.slice) == "flag_thresholds" for t in par.targets)
    if isinstance(par, ast.keyword) and par.value is node:
        return par.arg == "flag_thresholds"
    return False


def ft_scan_tree(tree, name, package, ff, fuw, strict, unit_scope, dep=frozenset()):
    """The ft_scan hits of one module (4.7): flag thresholds read outside FLAG_FUNCTIONS by any spelling (called or
    not); registry thresholds read outside FLAG_FUNCTIONS; flag units read in a stage module outside FLAG_FUNCTIONS /
    FLAG_UNIT_WRITERS; the names of FT_FORBIDDEN in a strict module. thresholds_in_effect() whose value goes straight
    into the 'flag_thresholds' record of 3.1.10 is the one call allowed outside them."""
    refs = FlagsRefs(tree, package)
    encl = enclosing(tree, name)
    defs = top_def_names(tree)
    ds = docstring_ids(tree)
    parents = _parents(tree)
    hits = []
    for n in ast.walk(tree):
        q = encl.get(id(n), "")
        where = f"{name}:{getattr(n, 'lineno', 0)}"
        fn = refs.attr_of(n)
        if fn in FT_THRESHOLD_CALLS and q not in ff:
            call = parents.get(id(n))
            if not (fn == "thresholds_in_effect" and isinstance(call, ast.Call) and call.func is n
                    and _into_record(call, parents)):
                hits.append(f"{where} flags.{fn} read outside FLAG_FUNCTIONS ({q or 'module level'})")
        if fn in FT_UNIT_CALLS and unit_scope and q not in ff and q not in fuw:
            hits.append(f"{where} flags.{fn} read in a stage module outside FLAG_FUNCTIONS / FLAG_UNIT_WRITERS")
        if isinstance(n, ast.Attribute):
            if n.attr == "thresholds" and isinstance(n.ctx, ast.Load) and q not in ff \
                    and refs.from_registry(n.value):
                hits.append(f"{where} .thresholds of a registry entry outside FLAG_FUNCTIONS")
            if strict and n.attr in FT_FORBIDDEN and defs.get(id(n)) not in dep:
                hits.append(f"{where} uses {n.attr}")
        elif isinstance(n, ast.Subscript):
            key = _const_str(n.slice)
            if key == "thresholds" and q not in ff and refs.from_registry(n.value):
                hits.append(f"{where} ['thresholds'] of a registry entry outside FLAG_FUNCTIONS")
            if unit_scope and strict and isinstance(n.ctx, ast.Load) and q not in ff and isinstance(
                    n.value, ast.Subscript) and _const_str(n.value.slice) == "flag_thresholds":
                hits.append(f"{where} reads a threshold out of a 'flag_thresholds' record outside FLAG_FUNCTIONS")
        elif isinstance(n, ast.Call):
            if dotted(n.func) == "getattr" and len(n.args) >= 2 and _const_str(n.args[1]) == "thresholds" \
                    and q not in ff and refs.from_registry(n.args[0]):
                hits.append(f"{where} getattr(..., 'thresholds') of a registry entry outside FLAG_FUNCTIONS")
        elif isinstance(n, ast.Name):
            if strict and n.id in FT_FORBIDDEN and isinstance(n.ctx, ast.Load) and defs.get(id(n)) not in dep:
                hits.append(f"{where} uses {n.id}")
        elif isinstance(n, ast.alias):
            if strict and (n.asname or n.name).split(".")[-1] in FT_FORBIDDEN:
                hits.append(f"{where} imports {n.name}")
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in ds:
            v = n.value
            if ("flags_registry.json" in v or "data/flags" in v) and q not in ff and name != "tahoemap.schema":
                hits.append(f"{where} names the registry files outside FLAG_FUNCTIONS")
            if unit_scope and ("/flags/" in v or v.endswith("_record.parquet")) and q not in ff | fuw:
                hits.append(f"{where} names a flag unit path ({v!r}) outside FLAG_FUNCTIONS / FLAG_UNIT_WRITERS")
    return hits


# Negative controls of ft_scan (brief 4: a check that passes on nothing must be visible). Each snippet is scanned as
# a converted stage module 'tahoemap.zz_control' with no FLAG_FUNCTIONS; (snippet, minimum hits). The last ones
# are the allowed spellings: 0 hits.
FT_CONTROLS = (
    ("from tahoemap import flags as F\ndef run():\n    return F.threshold('a', 'b')\n", 1),
    ("from . import flags as F\nGET = F.threshold\ndef run():\n    return GET('a', 'b')\n", 1),
    ("import importlib\ndef run():\n    return importlib.import_module('tahoemap.flags').threshold('a', 'b')\n", 1),
    ("import importlib\nF = importlib.import_module('.flags', 'tahoemap')\ndef run():\n    t = F.threshold\n", 1),
    ("from . import flags as F\ndef run(fid):\n    return F.registry()[fid].thresholds\n", 1),
    ("from . import flags as F\ndef run(fid):\n    e = F.entry(fid)\n    return e.thresholds['x']['value']\n", 1),
    ("from . import flags as F\ndef run():\n    for fid, e in F.registry().items():\n        x = e.thresholds\n",
     1),
    ("from .flags import threshold as t\ndef run():\n    return t('a', 'b')\n", 1),
    ("from .flags import *\ndef run():\n    return threshold('a', 'b')\n", 1),
    ("import tahoemap as T\ndef run():\n    return T.flags.thresholds_in_effect('tables')\n", 1),
    ("from . import flags\ndef run():\n    return getattr(flags, 'threshold')('a', 'b')\n", 1),
    ("from . import flags\ndef run():\n    return vars(flags)['threshold']('a', 'b')\n", 1),
    ("import sys\ndef run():\n    return sys.modules['tahoemap.flags'].threshold('a', 'b')\n", 1),
    ("from . import flags\ndef run():\n    t = flags.thresholds_in_effect('tables')\n    return t\n", 1),
    ("from . import flags\ndef run(out):\n    m = flags.read_mask(out, 'a')\n    return m\n", 1),
    ("def run(info):\n    return info['flag_thresholds']['a']['b'] * 2\n", 1),
    ("from . import flags\ndef run(info):\n    info['flag_thresholds'] = flags.thresholds_in_effect('tables')\n",
     0),
    ("from . import flags\ndef run():\n    return {'flag_thresholds': flags.thresholds_in_effect('tables')}\n", 0),
    ("from . import common\ndef run():\n    return common.stage_records('tables')\n", 0),
)


def ft_controls():
    """Problems of the negative controls: a spelling the scan does not see, or an allowed spelling it reports."""
    probs = []
    for i, (src, want) in enumerate(FT_CONTROLS):
        hits = ft_scan_tree(ast.parse(src), "tahoemap.zz_control", "tahoemap", FT_ALLOW, set(), True, True)
        if (want and len(hits) < want) or (not want and hits):
            probs.append(f"control {i + 1} ({src.splitlines()[-1].strip()!r}): {len(hits)} hit(s), expected "
                         f"{'at least ' + str(want) if want else 0}")
    return probs


def split_identifier(name):
    """Parts of an identifier split at _ . - / and lower-to-upper changes; plus adjacent pairs joined by a space."""
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(name))
    parts = [p for p in re.split(r"[_.\-/\s*{}:]+", s) if p]
    return parts + [f"{a} {b}" for a, b in zip(parts, parts[1:])]


def identifier_hits(name):
    return sorted({h[0].lower() for p in split_identifier(name) for h in common.banned_hits(p)})


_SOURCE_IDS = []


def source_identifiers():
    if not _SOURCE_IDS:
        try:
            _SOURCE_IDS.append(set(schema.source_identifiers()))
        except Exception:  # noqa: BLE001
            return set()
    return set(_SOURCE_IDS[0])


_SPAN_RE = re.compile(r"`[^`]*`")


def prose(text, identifiers=()):
    """Text with identifier spans removed (1.6): backticked text, declared names, paths, module paths. A plain word
    counts as an identifier only when it is the whole text; names with '_', '.', '/', '-' or inner capitals are
    removed wherever they stand."""
    t = str(text)
    if t.strip() in identifiers:
        return ""
    t = _SPAN_RE.sub(" ", t)
    for ident in sorted(source_identifiers(), key=len, reverse=True):     # a part's SOURCE_IDENTIFIERS (6.1)
        t = re.sub(r"(?<![\w-])" + re.escape(ident) + r"(?![\w-])", " ", t)
    for ident in sorted(identifiers, key=len, reverse=True):
        if ident and re.search(r"[_./\-]|[a-z][A-Z]", ident) and ident in t:
            t = re.sub(r"(?<![\w./-])" + re.escape(ident) + r"(?![\w/-])", " ", t)
    t = re.sub(r"\b(?:tahoemap|common|flags|schema|keys|cli)(?:\.[A-Za-z_][A-Za-z0-9_]*)+", " ", t)
    t = re.sub(r"\b[\w.-]+/[\w./*{}-]+", " ", t)
    return t


def a5_hits(text, identifiers=()):
    t = prose(text, identifiers)
    words = sorted({h[0] for h in common.banned_hits(t)})
    signs = [c for c in common.BANNED_SIGNS if c in t]
    return words + signs


@contextlib.contextmanager
def patched(obj, **attrs):
    old = {k: getattr(obj, k) for k in attrs if hasattr(obj, k)}
    missing = [k for k in attrs if not hasattr(obj, k)]
    for k, v in attrs.items():
        setattr(obj, k, v)
    try:
        yield
    finally:
        for k, v in old.items():
            setattr(obj, k, v)
        for k in missing:
            delattr(obj, k)


@contextlib.contextmanager
def env(**kv):
    old = {k: os.environ.get(k) for k in kv}
    for k, v in kv.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    try:
        yield
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def integration():
    return os.environ.get("TAHOEMAP_INTEGRATION", "") not in ("", "0")


# ============================================================================= static checks
def expected_active():
    """active_stages() by the substitution rules of 2.1."""
    order = list(EXPECTED_STAGES)
    if not os.path.exists(os.path.join(PKG, "comparisons.py")):
        order[order.index("comparisons")] = "direction"
    if not os.path.exists(os.path.join(PKG, "xref.py")) and not os.path.isdir(os.path.join(PKG, "xref")):
        order.remove("xref")
    numeric = [s for s in order if s in EXPECTED_STAGES[:8] or s == "direction"]
    if any(not common.is_converted(s) for s in numeric):
        order.remove("reference")
        order.insert(order.index("tensor") + 1, "reference")
    return order


def c_stage_order():
    probs = []
    if not isinstance(common.STAGES, list):
        probs.append(f"STAGES is a {type(common.STAGES).__name__}, not a list")
    if list(common.STAGES) != EXPECTED_STAGES:
        probs.append(f"STAGES {list(common.STAGES)} != {EXPECTED_STAGES}")
    for name, want in (("NUMERIC_STAGES", EXPECTED_STAGES[:8]), ("XREF_STAGES", ["reference", "xref"]),
                       ("SURFACE_STAGES", ["validate", "vault", "map", "explorer"])):
        if list(getattr(common, name)) != want:
            probs.append(f"{name} {list(getattr(common, name))} != {want}")
    if dict(common.LEGACY_STAGES) != {"comparisons": "direction"}:
        probs.append(f"LEGACY_STAGES {common.LEGACY_STAGES}")
    want_mod = {"build": "stream", "effects": "atlas_core", "tensor": "tensor", "tables": "tables", "embed": "embed",
                "relations": "relations", "graph": "graph", "comparisons": "comparisons", "reference": "reference",
                "xref": "xref", "validate": "validate", "vault": "vault", "map": "html_map", "explorer": "explorer",
                "direction": "direction"}
    from tahoemap import cli
    for s, m in want_mod.items():
        if common.STAGE_MODULES.get(s) != m or cli.STAGE_MODULE.get(s) != m:
            probs.append(f"STAGE_MODULE[{s}] = {common.STAGE_MODULES.get(s)} / {cli.STAGE_MODULE.get(s)}, not {m}")
        if s not in common.STAGE_DIRS:
            probs.append(f"STAGE_DIRS has no {s}")
    want_dirs = {"build": "atlas", "effects": "atlas/effects", "validate": "validation", "map": "map",
                 "explorer": "explorer", "comparisons": "comparisons", "xref": "xref", "reference": "reference"}
    for s, d in want_dirs.items():
        if common.STAGE_DIRS.get(s) != d:
            probs.append(f"STAGE_DIRS[{s}] = {common.STAGE_DIRS.get(s)}, not {d}")
    act, exp = common.active_stages(), expected_active()
    if act != exp:
        probs.append(f"active_stages() {act} != {exp} (substitution rules of 2.1)")
    if integration() and act != EXPECTED_STAGES:
        probs.append("integration mode: active_stages() differs from STAGES")
    hl = list(cli.HARDLINK_DIRS)
    want_hl = [common.STAGE_DIRS[s] for s in act if s in common.NUMERIC_STAGES or s == "direction"]
    want_hl = [d for d in want_hl if not any(d.startswith(o + "/") for o in want_hl)]   # atlas holds atlas/effects
    if sorted(hl) != sorted(want_hl):
        probs.append(f"HARDLINK_DIRS {hl} != the numeric folders of active_stages() {want_hl}")
    return verdict(probs, counted=f"; STAGES {len(common.STAGES)}; active: {' '.join(act)}; substitutions: "
                   f"{len(common.legacy_substitutions())}")


def _norm_sig(s):
    return str(s).replace("pandas.core.frame.DataFrame", "pandas.DataFrame").replace("pd.DataFrame",
                                                                                     "pandas.DataFrame")


def c_signatures():
    probs = []
    for k, want in SIGNATURES.items():
        m, a = k.split(".", 1)
        mod = importlib.import_module("tahoemap." + m)
        f = getattr(mod, a, None)
        if f is None:
            probs.append(f"{k}: missing")
            continue
        try:
            got = _norm_sig(inspect.signature(f))
        except (TypeError, ValueError) as e:
            probs.append(f"{k}: no signature ({e})")
            continue
        if got != _norm_sig(want):
            probs.append(f"{k}: {got} != pinned {want}")
    n_names = 0
    for m, names in SIGNATURE_NAMES.items():
        mod = importlib.import_module("tahoemap." + m)
        for n in names:
            n_names += 1
            if not hasattr(mod, n):
                probs.append(f"{m}.{n}: missing")
    return verdict(probs, counted=f"; {len(SIGNATURES)} signatures, {n_names} names")


def resolve_function(fq):
    """(module name, file, qualname) of 'tahoemap.mod.sub.func' (the longest module prefix with a file), or None."""
    parts = fq.split(".")
    for i in range(len(parts) - 1, 1, -1):
        mod = ".".join(parts[:i])
        rel = os.path.join(REPO, *parts[:i])
        for f in (rel + ".py", os.path.join(rel, "__init__.py")):
            if os.path.isfile(f):
                return mod, f, ".".join(parts[i:])
    return None


def qualname_defined(path, qual):
    body = parse(path).body
    for part in qual.split("."):
        nxt = None
        for st in body:
            if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and st.name == part:
                nxt = st
        if nxt is None:
            return False
        body = nxt.body
    return True


def c_flags_registry():
    probs = list(flags.problems())
    hdr = flags.header()
    for k, v in (("format", 1), ("storage_dense_max", 268435456)):
        if hdr.get(k) != v:
            probs.append(f"registry header {k} = {hdr.get(k)!r}, not {v!r}")
    if not isinstance(hdr.get("sources"), list) or hdr.get("flags") != []:
        probs.append("registry header: 'sources' (list) and 'flags': [] (the contract defines no flag)")
    reg = flags.registry() if not probs else {}
    idents = source_identifiers()
    legacy = []
    for fid, e in reg.items():
        texts = [("rule", e.rule), ("definition", e.definition), ("template", e.template)]
        texts += [(f"threshold {n}", t.get("definition", "")) for n, t in e.thresholds.items()]
        texts += [(f"field {n}", f.get("definition", "")) for n, f in e.fields.items()]
        for where, t in texts:
            hits = a5_hits(t, idents | set(e.fields) | set(e.thresholds))
            if hits:
                probs.append(f"{fid} {where}: {hits}")
        if identifier_hits(fid):
            probs.append(f"{fid}: id holds {identifier_hits(fid)}")
        r = resolve_function(e.function)
        if r is None:
            probs.append(f"{fid}: function {e.function}: no module")
            continue
        mod, path, qual = r
        if common._static_contract(path) == common.CONTRACT and mod not in legacy_named():
            if not qualname_defined(path, qual):
                probs.append(f"{fid}: function {e.function} is not defined")
        elif not qualname_defined(path, qual):
            legacy.append(f"{fid}: {e.function} (module not converted)")
    parts = sorted(glob.glob(os.path.join(REPO, *flags.PARTS_DIR.split("/"), "*.json")))
    return verdict(probs, legacy, counted=f"; {len(reg)} flags in {len(parts)} part(s)")


def suite_list_wording(rel, text):
    """Brief 3.6 (R6): the lists compiled for this suite are never called published lists in the user's docs; the
    flag source suite_list:<list> is described as compiled for this suite, not published, off by default."""
    probs = []
    for i, line in enumerate(text.splitlines(), 1):
        low = line.lower()
        if re.search(r"published (suite|ai-compiled|curated) lists?\b", low):
            probs.append(f"{rel}:{i}: calls the suite lists published")
        if "`suite_list:<list>`" in line and line.startswith("|") and not (
                "compiled for this suite" in low and "not a published list" in low and "off by default" in low):
            probs.append(f"{rel}:{i}: the source suite_list:<list> is not described as compiled for this suite, not "
                         "a published list, off by default")
    return probs


def c_flags_doc():
    probs = []
    p = os.path.join(REPO, "docs", "flags.md")
    parts = sorted(glob.glob(os.path.join(REPO, *flags.PARTS_DIR.split("/"), "*.json")))
    pkgs = []
    for f in parts:
        with open(f, encoding="utf-8") as fh:
            pkgs.append(json.load(fh).get("part", ""))
    if not os.path.isfile(p):
        probs.append("docs/flags.md is missing")
    else:
        with open(p, encoding="utf-8") as fh:
            text = fh.read()
        low = text.lower()
        for word in ("format", "sources", "storage", "test modes", "render"):
            if word not in low:
                probs.append(f"docs/flags.md does not state the {word}")
        generic = "docs/flags/<package>.md" in text        # the rule naming every part doc (one per part)
        for pkg in pkgs:
            if f"docs/flags/{pkg}.md" not in text and not generic:
                probs.append(f"docs/flags.md does not list docs/flags/{pkg}.md")
        hits = a5_hits(text, source_identifiers())
        if hits:
            probs.append(f"docs/flags.md: {hits}")
        probs += suite_list_wording("docs/flags.md", text)
    cp = os.path.join(REPO, "docs", "contract.md")
    if os.path.isfile(cp):
        with open(cp, encoding="utf-8") as fh:
            probs += suite_list_wording("docs/contract.md", fh.read())
    for pkg in pkgs:
        d = os.path.join(REPO, "docs", "flags", f"{pkg}.md")
        if not os.path.isfile(d):
            probs.append(f"docs/flags/{pkg}.md is missing")
            continue
        with open(d, encoding="utf-8", newline="") as fh:
            if fh.read() != flags.doc_markdown(pkg):
                probs.append(f"docs/flags/{pkg}.md differs from flags.doc_markdown({pkg!r})")
    for d in glob.glob(os.path.join(REPO, "docs", "flags", "*.md")):
        if os.path.basename(d)[:-3] not in pkgs:
            probs.append(f"{os.path.relpath(d, REPO)}: no registry part of that package")
    return verdict(probs, counted=f"; {len(pkgs)} part doc(s)")


TOP_FILES = ("run_options.json", "run.log", "console.log", "console.log.prev", "download.log", ".not_tahoe_input",
             ".job.pid", ".pipeline.lock", "stages/build.json", "stages/xref.json", "atlas/reused_from.json",
             "duplicated_from.json")


def c_schema():
    probs = list(schema.check_records())
    sch = schema.load()
    allowed = ("tahoemap.schema", "tahoemap.xref_registry")
    for f in sorted(glob.glob(os.path.join(PKG, "schema_parts", "*.py"))):
        name = "tahoemap.schema_parts." + os.path.basename(f)[:-3]
        tree = parse(f)
        for st in tree.body:
            mods = []
            if isinstance(st, ast.Import):
                mods = [a.name for a in st.names]
            elif isinstance(st, ast.ImportFrom):
                base = resolve_from(st, "tahoemap.schema_parts")
                mods = [base] if base != "tahoemap" else [f"tahoemap.{a.name}" for a in st.names]
            for m in mods:
                if m.startswith("tahoemap") and m not in allowed:
                    probs.append(f"{name}: imports {m} at module level (a part imports only {allowed})")
    for rel in TOP_FILES:
        try:
            if schema.spec_for(rel) is None:
                probs.append(f"no FileSpec for the OUT file {rel}")
        except schema.SchemaError as e:
            probs.append(str(e))
    if "contract" not in schema.landed_packages():
        probs.append("schema_parts/contract.py is not found by landed_packages()")
    return verdict(probs, counted=f"; {len(sch.specs)} FileSpecs, {len(sch.axes)} axes, {len(sch.entities)} entities, "
                   f"{len(sch.options)} part options; parts: {', '.join(sorted(sch.parts))}")


def c_ft_scan():
    ff = set(flags.FLAG_FUNCTIONS) | FT_ALLOW
    fuw = set(schema.load().flag_unit_writers)
    legacy_mods = legacy_named()
    stage_mods = {"tahoemap." + m for m in common.STAGE_MODULES.values()}
    surface = {"tahoemap." + m for m in SURFACE_MODULES}
    probs, legacy, n_mod = [], [], 0
    probs += ft_controls()
    for name, path, conv in module_files():
        if name == "tahoemap.flags":
            continue
        n_mod += 1
        tree = parse(path)
        strict = conv and name not in legacy_mods
        unit_scope = name in stage_mods and name not in surface
        hits = ft_scan_tree(tree, name, package_of(name, path), ff, fuw, strict, unit_scope,
                            module_dict_keys(tree, "DEPRECATED"))
        (probs if strict else legacy).extend(hits)
    return verdict(probs, legacy, counted=f"; {n_mod} modules, {len(ff)} allowed functions, "
                   f"{len(FT_CONTROLS)} negative controls")


# Negative controls of numeric_tree (R3): each snippet, scanned as the converted numeric module 'keys', must give at
# least one problem; the last ones are allowed spellings (0 problems).
NT_CONTROLS = (
    ("import os\nfrom . import common\ndef f(out):\n"
     "    return os.path.join(out, common.STAGE_DIRS[common.REFERENCE_STAGE], 'genes.parquet')\n", 1),
    ("import os\nfrom . import common\ndef f(out):\n    return os.path.join(out, common.REFERENCE_CACHE)\n", 1),
    ("from . import common\ndef f(a):\n    return common.cache_folder(a)\n", 1),
    ("from .common import XREF_STAGES, STAGE_DIRS\ndef f():\n    return [STAGE_DIRS[s] for s in XREF_STAGES]\n", 1),
    ("from . import common\ndef f():\n    return getattr(common, 'XREF_STAGE')\n", 1),
    ("from . import xref_registry\ndef f(out):\n    return xref_registry.read(out, 'reference/genes.parquet', 'k')\n",
     1),
    ("from .xref_registry import read as r\ndef f(out):\n    return r(out, 'x', 'k')\n", 1),
    ("import importlib\ndef f():\n    return importlib.import_module('tahoemap.reference')\n", 1),
    ("def f(out):\n    return out + '/xref/effects'\n", 1),
    ("from . import common\ndef f(out):\n    return common.STAGE_DIRS['tables']\n", 0),
)


def nt_controls():
    probs = []
    for i, (src, want) in enumerate(NT_CONTROLS):
        got = xref_registry.scan_module_source(src, "keys", f"control{i + 1}")
        if (want and len(got) < want) or (not want and got):
            probs.append(f"control {i + 1} ({src.splitlines()[-1].strip()!r}): {len(got)} problem(s), expected "
                         f"{'at least ' + str(want) if want else 0}")
    return probs


def c_numeric_tree():
    rep = xref_registry.numeric_tree_report(PKG)
    probs, legacy, n_conv = nt_controls(), [], 0
    for mod, r in sorted(rep.items()):
        if r["status"] == "converted":
            n_conv += 1
            probs += [f"{mod}: {p}" for p in r["problems"]]
        elif r["status"] == "legacy" and r["problems"]:
            legacy.append(f"{mod}: {len(r['problems'])} problem(s)")
    conv_probs = [p for mod, r in sorted(rep.items()) if r["status"] == "converted" for p in r["problems"]]
    if xref_registry.check_numeric_tree(PKG) != conv_probs:
        probs.append("check_numeric_tree() differs from the report's converted problems")
    return verdict(probs, legacy, counted=f"; {len(rep)} modules ({n_conv} converted), {len(NT_CONTROLS)} negative "
                   "controls")


def c_xref_uses():
    probs, n = [], 0
    dirs = tuple(common.STAGE_DIRS[s] + "/" for s in common.XREF_STAGES)
    numeric = {"tahoemap." + m for m in xref_registry.NUMERIC_MODULES}
    for name, path, conv in module_files():
        if not conv or name in numeric or name in legacy_named() or name.startswith("tahoemap.schema_parts") \
                or name == "tahoemap.xref_registry":
            continue
        n += 1
        for line, v in string_constants(parse(path)):
            if v.startswith(dirs) and xref_registry.covering_use(name, v) is None:
                probs.append(f"{name}:{line} reads {v!r} with no XrefUse covering it")
    return verdict(probs, counted=f"; {n} converted non-numeric modules")


def _tahoemap_module(name, cache={}):  # noqa: B006 - a cache on purpose
    if name not in cache:
        try:
            cache[name] = (importlib.import_module(name), None)
        except Exception as e:  # noqa: BLE001
            cache[name] = (None, f"{type(e).__name__}: {e}")
    return cache[name]


def _has_name(mod, name):
    if hasattr(mod, name):
        return True
    try:
        if importlib.util.find_spec(f"{mod.__name__}.{name}") is not None:
            return True
    except (ImportError, ValueError):
        pass
    dep = getattr(mod, "DEPRECATED", None)
    return callable(mod.__dict__.get("__getattr__")) and isinstance(dep, dict) and name in dep


def _function_level(tree):
    """ids of nodes inside a function body."""
    res = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for m in ast.walk(n):
                res.add(id(m))
    return res


def c_imports_resolve():
    probs, legacy, n_imp = [], [], 0
    for name, path, conv in module_files():
        if name.endswith("__main__"):
            continue
        mod, err = _tahoemap_module(name)
        if mod is None:
            third = re.search(r"No module named '([^'.]+)", err or "")
            if not conv and third and not third.group(1).startswith("tahoemap"):
                legacy.append(f"{name}: {err}")
            else:
                probs.append(f"{name} does not import: {err}")
    files = [(n, p, c) for n, p, c in module_files()]
    files += [(f"tests.{os.path.basename(p)[:-3]}", p, common._static_contract(p) == common.CONTRACT)
              for p in sorted(glob.glob(os.path.join(HERE, "*.py")))]
    retired = []
    for name, path, conv in files:
        tree = parse(path)
        pkg = package_of(name, path)
        inner = _function_level(tree)
        is_test = name.startswith("tests.")
        aliases = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom):
                base = resolve_from(n, pkg)
                if not (base == "tahoemap" or base.startswith("tahoemap.")):
                    continue
                n_imp += 1
                mod, err = _tahoemap_module(base)
                where = f"{os.path.relpath(path, REPO)}:{n.lineno}"
                if mod is None:
                    (legacy if (not conv and id(n) in inner) else probs).append(f"{where} {base}: {err}")
                    continue
                for a in n.names:
                    if a.name == "*":
                        continue
                    if not _has_name(mod, a.name):
                        gone = _tahoemap_module(f"{base}.{a.name}")[0] is None   # no attribute, no submodule
                        blk = _retired_scope_at(path, tree, n.lineno) if gone and is_test else ""
                        if gone and not is_test and not conv and id(n) in inner:
                            legacy.append(f"{where} {base}.{a.name}: deleted")         # 7.2: LEGACY
                        elif blk and not integration():
                            retired.append(f"{where} {base}.{a.name}: deleted, inside {blk} (retired)")   # 7.2
                        else:
                            probs.append(f"{where} from {base} import {a.name}: no such name")
                    else:
                        sub = getattr(mod, a.name, None)
                        if isinstance(sub, types.ModuleType):
                            aliases[a.asname or a.name] = sub
            elif isinstance(n, ast.Import):
                for a in n.names:
                    if a.name == "tahoemap" or a.name.startswith("tahoemap."):
                        n_imp += 1
                        mod, err = _tahoemap_module(a.name)
                        if mod is None:
                            probs.append(f"{os.path.relpath(path, REPO)}:{n.lineno} import {a.name}: {err}")
                        elif a.asname:
                            aliases[a.asname] = mod
        rebound = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        rebound |= {n.arg for n in ast.walk(tree) if isinstance(n, ast.arg)}
        for k in rebound:
            aliases.pop(k, None)
        for n in ast.walk(tree):
            if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and isinstance(n.value, ast.Name) \
                    and n.value.id in aliases and not _has_name(aliases[n.value.id], n.attr):
                assigned = any(isinstance(m, ast.Attribute) and isinstance(m.ctx, ast.Store) and m.attr == n.attr
                               and isinstance(m.value, ast.Name) and m.value.id == n.value.id for m in ast.walk(tree))
                if assigned:
                    continue
                where = f"{os.path.relpath(path, REPO)}:{n.lineno} {n.value.id}.{n.attr}"
                blk = _retired_scope_at(path, tree, n.lineno) if is_test else ""
                if blk and not integration():       # 7.2: a use of a deleted name inside a retired block (lookups--5)
                    retired.append(f"{where}: deleted, inside {blk} (retired)")
                else:
                    probs.append(f"{where}: no such name in {aliases[n.value.id].__name__}")
    blocks = sorted({r.rsplit("inside ", 1)[1][:-len(" (retired)")] for r in retired})
    return verdict(probs, legacy, counted=f"; {len(files)} files, {n_imp} tahoemap imports; RETIRED {len(retired)}"
                   + (f" in {len(blocks)} blocks ({'; '.join(blocks)})" if retired else ""))


_RETIRED_BLOCKS = {}


def _retired_block_at(path, lineno):
    """The id of the legacy test block holding line `lineno` of `path` when a retire entry is in force for it (contract
    8.6 as tests/run_tests.py applies it: Runner.retired, entries whose `until` package has not landed), with the
    block's line range in the current file (run_tests._blocks_of); '' otherwise (request surfaces-base--2)."""
    if "map" not in _RETIRED_BLOCKS:
        res = []
        try:
            if HERE not in sys.path:
                sys.path.insert(0, HERE)
            import run_tests as RT
            force = set(RT.Runner(False, None, schema.landed_packages()).retired)
            for stem in RT.LEGACY_FILES:
                p = os.path.join(HERE, stem + ".py")
                if not os.path.exists(p):
                    continue
                with open(p, encoding="utf-8") as fh:
                    text = fh.read()
                for n, ln, _al, _o in RT._blocks_of(stem, text):
                    if f"{stem}::{n}" in force and ln and ln[0]:
                        res.append((os.path.normcase(os.path.realpath(p)), int(ln[0]), int(ln[1]), f"{stem}::{n}"))
        except Exception:  # noqa: BLE001 - without the runner no block counts as retired (the import stays a FAIL)
            res = []
        _RETIRED_BLOCKS["map"] = res
    key = os.path.normcase(os.path.realpath(path))
    return next((b for f, a, z, b in _RETIRED_BLOCKS["map"] if f == key and a <= lineno <= z), "")


_RETIRED_HELPERS = {}


def _retired_scope_at(path, tree, lineno):
    """The retired block holding line `lineno` (_retired_block_at), or the block of a module-level function of the
    file whose every use in the file lies inside a retired block or inside another such function (a block's helper,
    e.g. checks.lookup_direction called only by a retired look-up block: request lookups--5); '' otherwise."""
    blk = _retired_block_at(path, lineno)
    if blk:
        return blk
    key = os.path.normcase(os.path.realpath(path))
    if key not in _RETIRED_HELPERS:
        funcs = {st.name: (st.lineno, getattr(st, "end_lineno", st.lineno)) for st in tree.body
                 if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef))}
        uses = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in funcs:
                uses.setdefault(n.id, []).append(n.lineno)
        res, changed = {}, True
        while changed:
            changed = False
            for name, span in funcs.items():
                if span in res or not uses.get(name):
                    continue
                blks = [_retired_block_at(path, ln) or next((b for (a, z), b in res.items() if a <= ln <= z), "")
                        for ln in uses[name]]
                if all(blks):
                    res[span] = blks[0]
                    changed = True
        _RETIRED_HELPERS[key] = res
    return next((b for (a, z), b in _RETIRED_HELPERS[key].items() if a <= lineno <= z), "")


def _calls_named(tree, fname):
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            if (isinstance(f, ast.Name) and f.id == fname) or (isinstance(f, ast.Attribute) and f.attr == fname):
                yield n


def c_seeds():
    probs, legacy, n = [], [], 0
    for name, path, conv in module_files():
        tree = parse(path)
        strict = conv and name not in legacy_named()
        for c in _calls_named(tree, "label_free_seed"):
            n += 1
            first = c.args[0] if c.args else None
            if not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
                (probs if strict else legacy).append(f"{name}:{c.lineno} label_free_seed without a literal purpose")
            for a in c.args[1:]:
                if isinstance(a, ast.JoinedStr) or (isinstance(a, ast.Constant) and isinstance(a.value, str)):
                    (probs if strict else legacy).append(f"{name}:{c.lineno} label_free_seed with a string part")
        for c in _calls_named(tree, "stable_seed"):
            (probs if strict else legacy).append(f"{name}:{c.lineno} calls stable_seed")
    return verdict(probs, legacy, counted=f"; {n} label_free_seed calls")


def c_one_definition():
    reg = flags.registry()
    thr = {t.upper() for e in reg.values() for t in e.thresholds}
    params = schema.load().params
    probs, legacy, n = [], [], 0
    for name, path, conv in module_files():
        tree = parse(path)
        strict = conv and name not in legacy_named()
        for st in tree.body:
            targets = []
            if isinstance(st, ast.Assign):
                targets = [t.id for t in st.targets if isinstance(t, ast.Name)]
            elif isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
                targets = [st.target.id]
            for t in targets:
                n += 1
                hit = None
                if t in thr:
                    hit = f"{name}:{st.lineno} {t} copies a registry threshold"
                pa = params.get(t)
                if pa is not None and pa.module != name and t not in module_dict_keys(tree, "DEPRECATED"):
                    hit = f"{name}:{st.lineno} {t} re-declares the parameter of {pa.module}"
                if hit:
                    (probs if strict else legacy).append(hit)
    skip = "" if "explorer-app" in landed() else " (the JS part runs once explorer-app lands)"
    return verdict(probs, legacy, counted=f"; {n} module-level names, {len(thr)} thresholds, {len(params)} "
                   f"parameters{skip}")


def _absent(path):
    if not os.path.exists(path):
        return True
    if os.path.isdir(path):
        for dp, dirs, fs in os.walk(path):
            if fs and os.path.basename(dp) != "__pycache__":
                return False
        return True
    return False


def c_deleted():
    probs, legacy = [], []
    ld = landed()
    for rel, owner in DELETED:
        if not _absent(os.path.join(REPO, *rel.split("/"))):
            (probs if owner in ld else legacy).append(f"{rel} exists (owner {owner})")
    n_files = 0
    for rel in tracked_files():
        if rel == "tests/test_contract.py":
            continue
        try:
            with open(os.path.join(REPO, rel), encoding="utf-8") as fh:
                text = fh.read()
        except (UnicodeDecodeError, OSError):
            continue
        n_files += 1
        for i, line in enumerate(text.splitlines(), 1):
            if any(re.search(p, line, re.I if "KEY" not in p else 0) for p in API_CLIENT_PATTERNS):
                (probs if strict_file(rel, ld) else legacy).append(f"{rel}:{i} names the API client or its key")
                break
    from tahoemap import cli
    p = cli.make_parser()
    cmds = set()
    opts = set()
    for act in p._actions:
        opts |= set(act.option_strings)
        if act.dest == "command" and act.choices:
            cmds |= set(act.choices)
    if "review" in cmds:
        probs.append("the parser offers the review command")
    gone = [o for o in REVIEW_OPTIONS if o in opts and o not in ("--only", "--limit", "--dry-run", "--tables")]
    if gone:
        probs.append(f"review options in the parser: {gone}")
    return verdict(probs, legacy, counted=f"; {len(DELETED)} paths, {n_files} text files, {len(cmds)} commands")


def c_vehicle():
    probs = []
    r = common.vehicle_rule(None)
    if (r.kind, r.value) != ("prefix", "DMSO") or common.vehicle_rule("  ") != r:
        probs.append(f"vehicle_rule(None) = {r}")
    labs = ["DMSO_TF", "DMSO", "dmso_x", "Drug_DMSO", "PBS", "PBS_1"]
    got = common.is_vehicle(labs, r).tolist()
    if got != [True, True, True, False, False, False]:
        probs.append(f"prefix rule on {labs}: {got}")
    rn = common.vehicle_rule(" PBS ")
    if (rn.kind, rn.value) != ("name", "PBS"):
        probs.append(f"vehicle_rule('PBS') = {rn}")
    got = common.is_vehicle(np.array(labs, dtype=object), rn).tolist()
    if got != [False, False, False, False, True, False]:
        probs.append(f"name rule on {labs}: {got}")
    rec = common.vehicle_record(labs, r)
    if rec != {"rule": "prefix", "value": "DMSO", "matched": ["DMSO", "DMSO_TF", "dmso_x"], "n_labels": 3}:
        probs.append(f"vehicle_record: {rec}")
    try:
        common.vehicle_record(["A", "B"], common.vehicle_rule("C"))
        probs.append("vehicle_record with no match did not raise VehicleError")
    except common.VehicleError:
        pass
    return verdict(probs, counted="; 7 cases")


def c_write_json():
    probs = []
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.json")
        common.write_json({"a": np.float32(1.5), "b": np.int64(3), "c": float("nan"), "d": [np.inf, -np.inf],
                           "e": np.array([1, 2]), "f": (1, 2), "g": np.bool_(True)}, p)
        with open(p, encoding="utf-8") as fh:
            got = json.load(fh)
        want = {"a": 1.5, "b": 3, "c": None, "d": [None, None], "e": [1, 2], "f": [1, 2], "g": True}
        if got != want:
            probs.append(f"converted values {got} != {want}")
        for bad, path in (({"k": {"s": {1, 2}}}, "k.s"), ({"k": [object()]}, "k")):
            try:
                common.write_json(bad, p)
                probs.append(f"no TypeError for {bad}")
            except TypeError as e:
                if path.split(".")[0] not in str(e):
                    probs.append(f"TypeError does not name the key path {path}: {e}")
        left = [f for f in os.listdir(d) if f != "x.json"]
        if left:
            probs.append(f"temporary files left: {left}")
        if common.read_json(os.path.join(d, "none.json"), default={"x": 1}) != {"x": 1}:
            probs.append("read_json default")
    return verdict(probs, counted="; 4 cases (types, NaN, set, object)")


# ----------------------------------------------------------------------------- keys (3.3.9, unit part)
def toy_design(seed=0):
    """A toy experiment: 2 plates x 6 slots, 3 lines, 3 drugs (one vehicle) at 5 drug-doses, 12 tokens; token 11 is
    a copy of token 10, tokens 8 and 9 read nothing."""
    rng = np.random.default_rng(seed)
    G, P, S, L = 12, 2, 6, 3
    wells = [(p, s) for p in range(P) for s in range(S)]
    W = len(wells)
    dd_drug = np.array([0, 1, 1, 2, 2])
    dd_conc = np.array([np.nan, 0.5, 5.0, 0.5, 5.0])
    well_dd = np.array([i % 5 for i in range(W)])
    prof_well = np.repeat(np.arange(W), L)
    prof_line = np.tile(np.arange(L), W)
    n_prof = W * L
    counts = rng.poisson(rng.uniform(1, 30, size=G), size=(n_prof, G)).astype(np.float32)
    counts[:, 8:10] = 0
    counts[:, 11] = counts[:, 10]
    n_cells = rng.integers(5, 60, size=n_prof)
    return {"counts": counts, "n_cells": n_cells, "prof_well": prof_well, "prof_line": prof_line,
            "well_plate": np.array([p for p, _ in wells]), "well_slot": np.array([s for _, s in wells]),
            "well_dd": well_dd, "dd_drug": dd_drug, "dd_conc": dd_conc,
            "token_id": np.arange(G) + 100, "symbol": np.array([f"G{i}" for i in range(G)], dtype=object),
            "ensembl": np.array([f"E{i}" for i in range(G)], dtype=object),
            "line": np.array([f"CVCL_{i}" for i in range(L)], dtype=object),
            "plate": np.array([f"plate{i}" for i in range(P)], dtype=object),
            "sample": np.array([f"smp{i}" for i in range(W)], dtype=object),
            "drug": np.array(["DMSO_TF", "DrugA", "DrugB"], dtype=object),
            "dose": np.array(["vehicle", "0.5uM", "5uM", "0.5uM", "5uM"], dtype=object)}


def toy_keys(t, row_order=None, split=3):
    """Key tables of a toy design (the steps core runs, 3.3.2-3.3.4)."""
    counts, n_cells = t["counts"], t["n_cells"]
    n_prof, G = counts.shape
    order = np.arange(n_prof) if row_order is None else np.asarray(row_order)
    acc = keys.DigestAccumulator(G)
    pf = np.zeros(n_prof, dtype=np.uint64)
    for chunk in np.array_split(order, split):
        pf[chunk] = acc.add(counts[chunk], n_cells[chunk])
    rt, dg = acc.tokens()
    res = {"gene": keys.gene_keys(rt, dg, t["token_id"], t["symbol"], t["ensembl"])}
    preads = counts.sum(axis=1, dtype=np.float64)
    L, W = len(t["line"]), len(t["sample"])

    def ent(group, n, consts):
        return keys.entity_reads(preads, group, n), keys.entity_digests(pf, group, n, consts)
    lr, ld = ent(t["prof_line"], L, keys.C_LINE)
    res["line"] = keys.line_keys(lr, ld, t["line"], np.zeros(L, dtype=bool))
    pp = t["well_plate"][t["prof_well"]]
    pr, pd_ = ent(pp, len(t["plate"]), keys.C_PLATE)
    plates = res["plate"] = keys.plate_ranks(pr, pd_, t["plate"])
    pidx = {lab: i for i, lab in enumerate(plates["plate_label"])}
    well_pi = np.array([pidx[t["plate"][p]] for p in t["well_plate"]])
    wr, wd = ent(t["prof_well"], W, keys.C_WELL)
    res["well"] = keys.well_keys(well_pi, t["well_slot"], wr, wd, t["sample"],
                                 plate_tie_size=plates["plate_rank_tie_size"].to_numpy())
    pdrug = t["dd_drug"][t["well_dd"][t["prof_well"]]]
    dr, dd_ = ent(pdrug, len(t["drug"]), keys.C_DRUG)
    iv = common.is_vehicle(t["drug"], common.vehicle_rule(None))
    drugs = res["drug"] = keys.drug_keys(dr, dd_, t["drug"], iv)
    rank = {lab: i for i, lab in enumerate(drugs["drug"])}
    dd_rank = np.array([rank[t["drug"][d]] for d in t["dd_drug"]])
    pdd = t["well_dd"][t["prof_well"]]
    ddr, ddd = ent(pdd, len(t["dose"]), keys.C_DD)
    res["dd"] = keys.dd_keys(dd_rank, t["dd_conc"], ddr, ddd, t["drug"][t["dd_drug"]], t["dose"],
                             np.array(["uM"] * len(t["dose"]), dtype=object), iv[t["dd_drug"]],
                             drug_tie_first=keys.tie_first(drugs["drug_key_tie_group"].to_numpy()))
    return res


LABEL_COLS = {"gene": ("token_id", "symbol", "ensembl_id"), "line": ("cell_line_id",), "plate": ("plate_label",),
              "well": ("sample",), "drug": ("drug",), "dd": ("drug", "dose")}


def _same_but_labels(a, b, ent):
    lab = LABEL_COLS[ent]
    ca = [c for c in a.columns if c not in lab]
    return a[ca].reset_index(drop=True).equals(b[ca].reset_index(drop=True))


def c_keys():
    probs = []
    t = toy_design(0)
    base = toy_keys(t)
    # (d) ties of identical and zero-read tokens
    g = base["gene"]
    for toks, what in (([110, 111], "identical tokens"), ([108, 109], "zero-read tokens")):
        rows = g[g.token_id.isin(toks)]
        if rows.gene_key_tie_group.nunique() != 1 or (rows.gene_key_tie_group < 0).any() \
                or (rows.gene_key_tie_size != 2).any():
            probs.append(f"(d) {what}: tie groups {rows.gene_key_tie_group.tolist()}, sizes "
                         f"{rows.gene_key_tie_size.tolist()}")
    if (g.gene_key_tie_group >= 0).sum() != 4:
        probs.append(f"(d) {(g.gene_key_tie_group >= 0).sum()} tied tokens, expected 4")
    # (a) relabelling
    rng = np.random.default_rng(1)
    t2 = dict(t)
    maps = {}
    for k in ("symbol", "ensembl", "line", "plate", "sample", "drug", "dose"):
        new = np.array([f"x{rng.integers(1e9)}_{i}" for i in range(len(t[k]))], dtype=object)
        if k == "drug":
            new[0] = "DMSO_" + new[0]
        t2[k] = new
        maps[k] = dict(zip(t[k], new))
    t2["token_id"] = rng.permutation(t["token_id"]) + 1000
    rel = toy_keys(t2)
    for ent in base:
        if not _same_but_labels(base[ent], rel[ent], ent):
            probs.append(f"(a) relabelled {ent}: key columns differ")
    for ent, col, mk in (("line", "cell_line_id", "line"), ("plate", "plate_label", "plate"),
                         ("drug", "drug", "drug")):
        b, r = base[ent], rel[ent]
        tied = b[[c for c in b.columns if c.endswith("tie_group")][0]].to_numpy() >= 0
        mapped = np.array([maps[mk][x] for x in b[col]], dtype=object)
        if not np.array_equal(mapped[~tied], r[col].to_numpy()[~tied]):
            probs.append(f"(a) relabelled {ent}: labels of untied rows do not map")
    # (b) permuted profile rows, file split, token ids
    perm = np.random.default_rng(2).permutation(len(t["counts"]))
    pk = toy_keys(t, row_order=perm, split=5)
    for ent in base:
        if not base[ent].equals(pk[ent]):
            probs.append(f"(b) permuted profile rows / split: {ent} differs")
    tp = np.random.default_rng(3).permutation(t["counts"].shape[1])
    t3 = dict(t)
    t3["counts"] = t["counts"][:, tp]
    for k in ("token_id", "symbol", "ensembl"):
        t3[k] = t[k][tp]
    g3 = toy_keys(t3)["gene"]
    if not _same_but_labels(g, g3, "gene"):
        probs.append("(b) permuted token columns: gene keys differ")
    untied = g.gene_key_tie_group.to_numpy() < 0
    if not np.array_equal(g.token_id.to_numpy()[untied], g3.token_id.to_numpy()[untied]):
        probs.append("(b) permuted token columns: untied tokens moved")
    # (c) negative controls
    t4 = dict(t)
    t4["counts"] = t["counts"].copy()
    t4["counts"][0, 3] += 1
    g4 = toy_keys(t4)["gene"]
    changed = g4.set_index("token_id").data_digest != g.set_index("token_id").data_digest
    if not changed.loc[103]:                       # every digest holds pf(p), so others change too (3.3.2)
        probs.append("(c) one count of token 103 changed: its data_digest did not change")
    others_a = [x for x in g.token_id if x != 103]
    others_b = [x for x in g4.token_id if x != 103]
    if others_a != others_b:
        probs.append("(c) one count changed: the other tokens moved")
    t5 = dict(t)
    t5["drug"] = t["drug"][[0, 2, 1]]
    d5 = toy_keys(t5)["drug"]
    r0 = dict(zip(base["drug"].drug, base["drug"].drug_rank))
    r5 = dict(zip(d5.drug, d5.drug_rank))
    if not (r5["DrugA"] == r0["DrugB"] and r5["DrugB"] == r0["DrugA"]):
        probs.append(f"(c) swapped drug data: ranks {r0} -> {r5}")
    t6 = dict(t)
    t6["drug"] = np.array(["DMSO_renamed", "zzz", "aaa"], dtype=object)
    d6 = toy_keys(t6)["dd"]
    if not _same_but_labels(base["dd"], d6, "dd"):
        probs.append("(c) renamed drugs and vehicle: dd order changed")
    # (e) tied plates
    pl = keys.plate_ranks([10, 10, 5], ["a" * 32, "a" * 32, "b" * 32], ["p1", "p0", "p2"])
    ts = pl.plate_rank_tie_size.to_numpy()
    wk = keys.well_keys([0, 1, 2], [0, 0, 0], [1, 1, 1], ["c" * 32] * 3, ["s0", "s1", "s2"], plate_tie_size=ts)
    vk = keys.vp_keys([0, 1, 2], [1.0, 1.0, 1.0], ["d", "d", "d"], [4, 4, 4], plate_tie_size=ts)
    if wk.well_plate_tied.tolist() != [True, True, False] or vk.vp_plate_tied.tolist() != [True, True, False]:
        probs.append(f"(e) tied plates: {wk.well_plate_tied.tolist()} {vk.vp_plate_tied.tolist()}")
    # (f) top_k with ties at the cut
    idx, tied, n = keys.top_k(np.array([5.0, 4, 4, 4, 3, np.nan]), 2, np.arange(6))
    if idx.tolist() != [0, 1] or tied != 2 or n != 5:
        probs.append(f"(f) top_k: {idx.tolist()}, tied beyond {tied}, n {n}")
    # (g) label_free_seed refuses text
    for bad in ("abc", 1.5):
        try:
            keys.label_free_seed("purpose_x", bad)
            probs.append(f"(g) label_free_seed accepted {bad!r}")
        except TypeError:
            pass
    if keys.label_free_seed("purpose_x", 3) != keys.label_free_seed("purpose_x", np.int64(3)):
        probs.append("(g) label_free_seed: int and numpy int differ")
    # (h) compound halves of tied drugs
    h = keys.compound_halves(6, np.array([0, 0, 2, 3, 3, 3]))
    if h[0] != h[1] or len({int(h[3]), int(h[4]), int(h[5])}) != 1:
        probs.append(f"(h) compound_halves: {h.tolist()}")
    return verdict(probs, counted="; cases a-h on a toy design of 36 profiles x 12 tokens")


# ----------------------------------------------------------------------------- cli and the launcher (3.6, 2.6, 2.7)
def _parser_info(p):
    cmds, opts = set(), {}
    for act in p._actions:
        for o in act.option_strings:
            opts[o] = act.dest
        if act.dest == "command" and act.choices:
            cmds |= set(act.choices)
    return cmds, opts


def _sh(args, cwd=None, envx=None, timeout=120):
    e = dict(os.environ)
    e.update(envx or {})
    r = subprocess.run(args, cwd=cwd, env=e, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def _launcher_update_case(work):
    """tahoe update on branch finalized: refused while the remote gate file does not start STATUS: PASS, pulled once
    it does; the branch and the incoming commits are printed first."""
    probs = []
    git = shutil.which("git")
    if git is None:
        return ["git is not on PATH (launcher update case not run)"]
    ge = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
          "GIT_COMMITTER_EMAIL": "t@example.invalid", "TAHOE_VENV": os.path.join(work, "no-venv"),
          "TAHOE_OUT": os.path.join(work, "out"), "TAHOE_DATA": os.path.join(work, "data")}
    origin, clone = os.path.join(work, "origin.git"), os.path.join(work, "clone")
    seed = os.path.join(work, "seed")
    os.makedirs(seed)
    shutil.copy2(os.path.join(REPO, "tahoe"), os.path.join(seed, "tahoe"))
    steps = [([git, "init", "-q", "-b", "finalized", seed], None), ([git, "add", "tahoe"], seed),
             ([git, "commit", "-q", "-m", "first"], seed), ([git, "clone", "-q", "--bare", seed, origin], None),
             ([git, "clone", "-q", origin, clone], None)]
    for cmd, cwd in steps:
        rc, txt = _sh(cmd, cwd, ge)
        if rc:
            return [f"git setup failed: {' '.join(cmd[1:3])}: {txt[-300:]}"]
    with open(os.path.join(seed, "new.txt"), "w") as fh:
        fh.write("x\n")
    for cmd in ([git, "add", "new.txt"], [git, "commit", "-q", "-m", "second commit"],
                [git, "push", "-q", origin, "finalized"]):
        _sh(cmd, seed, ge)
    rc, txt = _sh(["bash", os.path.join(clone, "tahoe"), "update"], clone, ge)
    if rc == 0 or "Not pulled" not in txt or "Branch: finalized" not in txt or "second commit" not in txt:
        probs.append(f"update without the gate file: exit {rc}: {txt[-400:]}")
    os.makedirs(os.path.join(seed, "plan", "deliveries"))
    with open(os.path.join(seed, "plan", "deliveries", "integration.md"), "w") as fh:
        fh.write("STATUS: PASS\n")
    for cmd in ([git, "add", "plan"], [git, "commit", "-q", "-m", "gate"], [git, "push", "-q", origin, "finalized"]):
        _sh(cmd, seed, ge)
    rc, txt = _sh(["bash", os.path.join(clone, "tahoe"), "update"], clone, ge)
    if rc != 0 or not os.path.exists(os.path.join(clone, "new.txt")) or "Updated" not in txt:
        probs.append(f"update with STATUS: PASS: exit {rc}: {txt[-400:]}")
    return probs


def c_cli():
    from tahoemap import cli
    probs = []
    p = cli.make_parser()
    cmds, opts = _parser_info(p)
    want_cmds = {"run", "status"} | set(common.STAGES) | set(cli.LOOKUPS) | set(cli.EXTRA_COMMANDS)
    if want_cmds - cmds:
        probs.append(f"commands missing from the parser: {sorted(want_cmds - cmds)}")
    if tuple(cli.EXTRA_COMMANDS) != ("dossier", "duplicate", "export"):
        probs.append(f"EXTRA_COMMANDS {cli.EXTRA_COMMANDS}")
    if tuple(cli.LOOKUPS) != ("gene", "drug", "line", "pair", "module", "similar", "signature"):
        probs.append(f"LOOKUPS {cli.LOOKUPS}")
    if "review" in cmds:
        probs.append("review command in the parser")
    for o in cli.all_options():
        for f in o.flags:
            if opts.get(f) != o.dest:
                probs.append(f"option {f}: dest {opts.get(f)}, declared {o.dest}")
    dests = [o.dest for o in cli.all_options()]
    if len(dests) != len(set(dests)):
        probs.append("two option records share a dest")
    if opts.get("--unreliable-plates") != "exclude_plates":
        probs.append("--unreliable-plates is not the alias of --exclude-plates")
    ro, rec = cli.result_options(), cli.recorded_options()
    want_r = {"effects": ("vehicle", "exclude_plates", "min_cells"), "xref": ("with_suite_lists", "with_tahoe_de",
              "xref_parts"), "validate": ("with_suite_lists",), "tensor": ("tensor_dtype", "no_well_tensor"),
              "build": ("layout",)}
    for st, ds in want_r.items():
        miss = [d for d in ds if d not in ro.get(st, ())]
        if miss:
            probs.append(f"RESULT options of {st} lack {miss}")
    for st in common.STAGES:
        for d in ("skip", "memory_gb"):
            if d not in rec.get(st, ()):
                probs.append(f"RECORDED options of {st} lack {d}")
    if "limit_files" not in rec.get("build", ()) or "offline" not in rec.get("reference", ()):
        probs.append("RECORDED: limit_files (build), offline (reference)")
    a = p.parse_args(["run", "--out", "/x", "--exclude-plates", "P1", "--memory-gb", "3", "--vehicle", "PBS"])
    if (a.exclude_plates, a.memory_gb, a.vehicle) != ("P1", 3.0, "PBS"):
        probs.append(f"parsed values {a.exclude_plates!r} {a.memory_gb!r} {a.vehicle!r}")
    a.data_in = "/x"
    if getattr(cli.atlas_args(a), "unreliable_plates", None) != "P1":
        probs.append("atlas_args does not pass --exclude-plates as unreliable_plates")
    # no process-wide warnings filter
    for f in ("cli.py", "__main__.py"):
        tree = parse(os.path.join(PKG, f))
        guarded = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.With) and any("catch_warnings" in dotted(i.context_expr.func)
                                               for i in n.items if isinstance(i.context_expr, ast.Call)):
                guarded |= {id(m) for m in ast.walk(n)}
        for c in _calls_named(tree, "filterwarnings"):
            if id(c) not in guarded:
                probs.append(f"{f}:{c.lineno} warnings.filterwarnings outside catch_warnings")
        for c in _calls_named(tree, "simplefilter"):
            if id(c) not in guarded:
                probs.append(f"{f}:{c.lineno} warnings.simplefilter outside catch_warnings")
    # --reuse-atlas adopts the build only
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "atlas"))
        common.write_json({"x": 1}, os.path.join(d, "atlas", "build_info.json"))
        ns = p.parse_args(["run", "--out", d, "--reuse-atlas", d])
        with patched(cli, build_complete=lambda out: True):
            cli.adopt_reused(ns)
        have = sorted(os.listdir(os.path.join(d, "stages")))
        if have != ["build.json"]:
            probs.append(f"adopt_reused stamped {have}, not the build only")
    # the launcher (Linux and macOS: bash)
    launcher = "launcher help/pass/update"
    with tempfile.TemporaryDirectory() as d:
        if os.name == "nt" or shutil.which("bash") is None:
            launcher = "launcher cases not run (no bash on this platform)"
            d = None
        ev = {"TAHOE_VENV": os.path.join(d or "", "no-venv"), "TAHOE_DATA": os.path.join(d or "", "data"),
              "TAHOE_OUT": os.path.join(d or "", "out")}
        rc, txt = _sh(["bash", os.path.join(REPO, "tahoe"), "help"], REPO, ev) if d else (0, " ".join(
            common.active_stages()))
        act = common.active_stages()
        if rc != 0 or " ".join(act) not in txt:
            probs.append(f"tahoe help does not list the stages {act} (exit {rc})")
        for w in ("review", "probable", "mimic"):
            if re.search(rf"\b{w}", txt, re.I):
                probs.append(f"tahoe help names {w!r}")
        if d:
            rc, txt = _sh(["bash", os.path.join(REPO, "tahoe"), "no-such-command-x"], REPO, ev)
            if "no-such-command-x" not in txt or "invalid choice" not in txt:
                probs.append(f"tahoe does not pass an unknown command to python -m tahoemap: {txt[-300:]}")
            probs += _launcher_update_case(d)
    with open(os.path.join(REPO, "tahoe"), encoding="utf-8") as fh:
        sh = fh.read()
    m = re.search(r"^cmd_test\(\) \{(.*?)^\}", sh, re.M | re.S)
    if not m or "tests/run_tests.py" not in m.group(1) or re.search(r"tests/test_(?!contract)\w+\.py", m.group(1)):
        probs.append("cmd_test does not run tests/run_tests.py only")
    for gone in ("cmd_review", "review_lock_pid", "job_is_review", "not_a_key"):
        if gone in sh:
            probs.append(f"the launcher still holds {gone}")
    if any(re.search(pat, sh, re.M) for pat in API_CLIENT_PATTERNS):
        probs.append("the launcher names the API client package or its key")
    return verdict(probs, counted=f"; {len(cmds)} commands, {len(opts)} option strings, {launcher}")


# ----------------------------------------------------------------------------- text of the tree (8.5)
def _length_files():
    res = []
    for rel in tracked_files():
        if rel.endswith(".py") or rel == "tahoe" or rel.startswith("tahoemap/explorer_app/"):
            res.append(rel)
    return res


def c_line_length():
    probs, legacy, n = [], [], 0
    ld = landed()
    for rel in _length_files():
        try:
            with open(os.path.join(REPO, rel), encoding="utf-8") as fh:
                lines = fh.read().splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        n += 1
        long_ = [i for i, line in enumerate(lines, 1) if len(line) > 120]
        if long_:
            (probs if strict_file(rel, ld) else legacy).append(f"{rel}: {len(long_)} line(s) > 120 (first {long_[0]})")
    return verdict(probs, legacy, counted=f"; {n} files")


def _model_hits(text, own=False):
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        t = line
        for ok in MODEL_NAME_ALLOWED:
            t = t.replace(ok, " ")
        for p in MODEL_NAME_PATTERNS:
            if re.search(p, t, re.I):
                hits.append((i, p))
                break
    if own:     # this file: its own pattern list (and this comment) are allowed
        hits = [h for h in hits if not text.splitlines()[h[0] - 1].lstrip().startswith(
            ("MODEL_NAME_PATTERNS", "r\"\\b", "API_CLIENT", "#", "(r\"", "\"--", "DELETED", "API_"))]
    return hits


def c_no_model_names():
    probs, legacy, n = [], [], 0
    ld = landed()
    own_pat = re.compile(r"^\s*(MODEL_NAME_PATTERNS|MODEL_NAME_ALLOWED|API_CLIENT_PATTERNS)\b|^\s+r\"")
    for rel in tracked_files():
        try:
            with open(os.path.join(REPO, rel), encoding="utf-8") as fh:
                text = fh.read()
        except (UnicodeDecodeError, OSError):
            continue
        n += 1
        lines = text.splitlines()
        hits = _model_hits(text)
        if rel == "tests/test_contract.py":
            hits = [h for h in hits if not own_pat.search(lines[h[0] - 1])
                    and "model-name check" not in lines[h[0] - 1] and "API client" not in lines[h[0] - 1]]
        if hits:
            (probs if strict_file(rel, ld) else legacy).append(
                f"{rel}: {len(hits)} line(s) (first {hits[0][0]}: {hits[0][1]})")
    return verdict(probs, legacy, counted=f"; {n} text files")


def c_deprecated_unused():
    names = {}
    for name, path, conv in module_files():
        for k in module_dict_keys(parse(path), "DEPRECATED"):
            names.setdefault(k, set()).add(name)
    probs, legacy, n = [], [], 0
    for name, path, conv in module_files():
        tree = parse(path)
        strict = conv and name not in legacy_named()
        own = module_dict_keys(tree, "DEPRECATED")
        writers = set(module_tuple(tree, "LEGACY_WRITERS"))
        defs = top_def_names(tree)
        encl = enclosing(tree, name)
        for n_ in ast.walk(tree):
            nm = None
            if isinstance(n_, ast.Name) and isinstance(n_.ctx, ast.Load):
                nm = n_.id
            elif isinstance(n_, ast.Attribute) and isinstance(n_.ctx, ast.Load):
                nm = n_.attr
            elif isinstance(n_, ast.alias):
                nm = (n_.name or "").split(".")[-1]
            if nm not in names:
                continue
            if nm in own or defs.get(id(n_)) in own:
                continue                      # the module that keeps the name (its own definitions)
            q = encl.get(id(n_), "")
            if q and q.split(".")[-1] in writers or any(q.startswith(f"{name}.{w}") for w in writers):
                continue
            n += 1
            (probs if strict else legacy).append(f"{name}:{getattr(n_, 'lineno', 0)} uses {nm}")
    legacy_mods = sorted({x.split(":")[0] for x in legacy})
    return verdict(probs, [f"{len(legacy)} uses in {len(legacy_mods)} legacy modules: {', '.join(legacy_mods)}"]
                   if legacy else [], counted=f"; {len(names)} deprecated names")


def c_legacy_inventory():
    mods = [(n, c) for n, p, c in module_files()]
    leg = sorted(n for n, c in mods if not c)
    named = sorted(legacy_named())
    subs = common.legacy_substitutions()
    dep = {}
    for name, path, conv in module_files():
        d = module_dict_keys(parse(path), "DEPRECATED")
        if d:
            dep[name] = len(d)
    detail = (f"{len(mods)} modules: {len(mods) - len(leg)} converted, {len(leg)} legacy; LEGACY_MODULES {named}; "
              f"substitutions {len(subs)}; DEPRECATED names {dep}")
    if leg or named or subs or any(dep.values()):
        return "LEGACY", detail + "; legacy: " + ", ".join(m.replace("tahoemap.", "") for m in leg)
    return "PASS", detail


def _option_names():
    from tahoemap import cli
    res = []
    for o in cli.all_options():
        res += [(f, o) for f in o.flags] + [(o.dest, o)]
    return res


def c_identifiers_schema():
    sch = schema.load()
    allow = source_identifiers()
    probs, legacy, n = [], [], 0

    def judge(name, where, legacy_unit=False):
        nonlocal n
        n += 1
        if name in allow:
            return
        hits = identifier_hits(name)
        if hits:
            (legacy if legacy_unit else probs).append(f"{where} {name!r}: {hits}")
    for s in list(sch.specs) + [x for lst in sch.inner_specs.values() for x in lst]:
        for seg in s.path.split("/"):
            judge(seg, f"FileSpec path {s.path}:")
        for c in s.columns:
            for seg in c.name.split("."):
                judge(seg, f"{s.path} column", str(c.definition).startswith("legacy:"))
    for p in sch.params.values():
        judge(p.name, "parameter")
    for f, o in _option_names():
        judge(f, "option", legacy_unit=(f == "--unreliable-plates"))
    for fid in flags.registry():
        judge(fid, "flag id")
    return verdict(probs, legacy, counted=f"; {n} names")


def c_flags_random_blocks():
    probs = []
    toy = flags.FlagEntry(id="toy_dense_level", level=("dd", "gene"), stage="effects", source="numeric",
                          function="tahoemap.tests.toy", rule="x > 0", definition="a toy flag", inputs=(),
                          thresholds={}, fields={}, template="toy", part="contract")
    n = 2 ** 25
    shape = (2 ** 10, n // 2 ** 10)
    comp = np.zeros(shape, dtype=bool)
    with patched(flags, entry=lambda fid: toy), env(TAHOEMAP_FLAGS_TEST="random:1"):
        tracemalloc.start()
        try:
            m = flags.mask("toy_dense_level", comp)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        if m.dtype != np.bool_ or m.shape != shape:
            probs.append(f"dense mask {m.dtype} {m.shape}")
        share = float(m.mean())
        if not 0.49 < share < 0.51:
            probs.append(f"dense random share {share:.4f}")
        if peak >= 8 * n:
            probs.append(f"peak traced memory {peak / 1e6:.0f} MB >= a float64 array of the level ({8 * n / 1e6:.0f} "
                         "MB)")
        m2 = flags.mask("toy_dense_level", comp)
        if not np.array_equal(m, m2):
            probs.append("random mode is not reproducible")
        ev = (np.array([0, 3, 7, 9]), np.array([5, 1, 2, 8]))
        v = flags.mask("toy_dense_level", np.zeros(4, dtype=bool), evaluated=ev)
        if v.shape != (4,) or v.dtype != np.bool_:
            probs.append(f"sparse random mask {v.dtype} {v.shape}, not a vector over the 4 evaluated positions")
        got = {}
        with patched(common, write_table=lambda df, out, rel, *a, **k: got.update(df=df)), \
                patched(flags, flag_folder=lambda fid: "atlas/effects/flags"):
            fin = flags.write("/nonexistent", "toy_dense_level", np.zeros(4, dtype=bool), evaluated=ev)
        df = got.get("df")
        pos = set(zip(*ev))
        if df is None or not set(zip(df.iloc[:, 0], df.iloc[:, 1])) <= pos or len(df) != int(fin.sum()):
            probs.append("sparse random record holds positions that were not evaluated")
    with env(TAHOEMAP_FLAGS_TEST="blank"), patched(flags, entry=lambda fid: toy):
        if flags.mask("toy_dense_level", np.ones((3, 3), dtype=bool)).any():
            probs.append("blank mode set a position")
    return verdict(probs, counted=f"; dense level of {n} positions, peak {peak / 1e6:.0f} MB traced")


def c_in_use_text():
    probs = []
    t = common.in_use_text("/x/y.npy", "WinError 32")
    if "review" in t.lower() or "/x/y.npy" not in t or "WinError 32" not in t:
        probs.append(f"in_use_text: {t[:200]}")
    tm = common.in_use_text("/x/dir", verb="move")
    if "review" in tm.lower() or "/x/dir" not in tm:
        probs.append(f"in_use_text (move): {tm[:200]}")
    if a5_hits(t) or a5_hits(tm):
        probs.append(f"in_use_text words: {a5_hits(t) + a5_hits(tm)}")
    e = common.FileInUse(t)
    if not isinstance(e, PermissionError):
        probs.append("FileInUse is not a PermissionError")
    doc = common.lock_state.__doc__ or ""
    if "review" in doc.lower():
        probs.append("lock_state's docstring names a review lock")
    return verdict(probs, counted="; 2 texts")


# ============================================================================= checks of a finished run
def out_files(out):
    """[(OUT-relative path, bytes)] of every file under OUT (temporaries *.tmp left out)."""
    res = []
    for dp, dirs, fs in os.walk(out):
        dirs.sort()
        for f in sorted(fs):
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, out).replace(os.sep, "/")
            if rel.endswith(".tmp"):
                continue
            try:
                res.append((rel, os.path.getsize(p)))
            except OSError:
                pass
    return res


def stage_of_file(rel):
    """The stage whose folder holds rel (the deepest folder: atlas/effects before atlas), or '' for OUT's top."""
    best, blen = "", -1
    for s, d in common.STAGE_DIRS.items():
        if (rel.startswith(d + "/")) and len(d) > blen:
            best, blen = s, len(d)
    return best


def json_leaves(obj, prefix=""):
    if isinstance(obj, dict) and obj:
        for k, v in obj.items():
            yield from json_leaves(v, f"{prefix}.{k}" if prefix else str(k))
    else:
        yield prefix, obj


def json_declared(path, value, cols):
    ps = path.split(".")
    for c in cols:
        cs = c.name.split(".")
        if len(cs) == len(ps) and all(a == "*" or a == b for a, b in zip(cs, ps)):
            return True
        if c.dtype == "json" and len(cs) < len(ps) and all(a == "*" or a == b for a, b in zip(cs, ps)):
            return True
    if value is None or value == {}:
        kids = [c for c in cols if c.name.startswith(path + ".")]
        return bool(kids) and all(c.nullable for c in kids)
    return False


def check_json_file(path, spec):
    with open(path, encoding="utf-8") as fh:
        obj = json.load(fh)
    if len(spec.columns) == 1 and spec.columns[0].name == "*":
        return [], obj
    probs = [f"undeclared key {k}" for k, v in json_leaves(obj) if k and not json_declared(k, v, spec.columns)]
    return probs, obj


# the text pandas reads as a missing number (its default list); only columns not declared "string" use it
CSV_NA = ["", "nan", "NaN", "-nan", "-NaN", "NA", "N/A", "n/a", "NULL", "null", "None", "<NA>", "#N/A", "#N/A N/A",
          "#NA", "1.#QNAN", "-1.#QNAN", "1.#IND", "-1.#IND"]


def read_text_table(p, spec):
    """A CSV / TSV unit read back for the FileSpec checks (request core--2): columns declared "string" as text (''
    kept), the other columns with pandas' default missing values (an empty float cell is NaN)."""
    sep = "\t" if spec.kind == "tsv" else ","
    strs = {c.name for c in spec.columns if c.dtype == "string"}
    head = [str(c) for c in pd.read_csv(p, sep=sep, nrows=0).columns]
    return pd.read_csv(p, sep=sep, dtype={c: str for c in head if c in strs}, keep_default_na=False,
                       na_values={c: CSV_NA for c in head if c not in strs})


def text_dtype_ok(want, got, series):
    """A dtype read back from CSV / TSV against the declared one, by family (request core--2): text carries no int
    width and no float32, so any int declared reads as int64, float32 / float64 as float64 (or int64 when the column
    holds integers only), bool as bool; a column without a value shows no dtype in text. Parquet and npy stay exact."""
    if schema._dtype_ok(want, got) or not len(series.dropna()):
        return True
    if want.startswith(("int", "uint")):
        return got in ("int64", "uint64")
    if want in ("float32", "float64") or want.startswith("option:"):
        return got in ("float64", "int64")
    return False


def text_frame_problems(df, spec):
    """schema.validate_frame of a CSV / TSV unit with the dtypes compared by family (text_dtype_ok)."""
    import dataclasses
    cols = []
    for c in spec.columns:
        if c.name in df.columns:
            got = schema.dtype_of_series(df[c.name])
            if got != c.dtype and text_dtype_ok(c.dtype, got, df[c.name]):
                c = dataclasses.replace(c, dtype=got)
        cols.append(c)
    return schema.validate_frame(df, dataclasses.replace(spec, columns=tuple(cols)))


PARQUET_BATCH_ROWS = 65_536     # rows per record batch of check_unit_file's parquet reader (request space--8)


def _rows_declared(spec, dims):
    return schema.dims_expr(spec.rows, dims) if spec.rows and not spec.rows.startswith(("rows:", "json:")) else None


def _order_keys(spec, columns):
    """(sort columns, ascending flags) of the declared order: the order columns, then the keys not among them; None
    when the spec declares no order or a column of it is absent."""
    order = [c.name for c in spec.columns if c.order]
    if not order or not all(c in columns for c in order):
        return None
    rest = [k for k in spec.keys if k not in order and k in columns]
    asc = [next(c.order for c in spec.columns if c.name == o) == "asc" for o in order]
    return order + rest, asc + [True] * len(rest)


def _in_order(df, cols, asc):
    """Whether the rows of df are in the declared order (a stable sort leaves them where they are; NaN last)."""
    df = df[cols].reset_index(drop=True)
    return df.sort_values(cols, ascending=asc, kind="stable").index.equals(df.index)


def _arrow_to_pandas(tbl):
    """A pyarrow table converted as pd.read_parquet converts it (pandas' own conversion where it has one)."""
    try:
        from pandas.io._util import arrow_table_to_pandas
    except ImportError:  # pragma: no cover - older pandas
        return tbl.to_pandas()
    return arrow_table_to_pandas(tbl)


def combine_dtypes(per_batch):
    """The schema.dtype_of_series name of a whole column from the names of its record batches (request space--8):
    a batch with no value ("empty") says nothing; integers read as float64 once any batch holds a null; a text
    column is "string" only when every batch holding a value is; otherwise the first batch holding a value decides
    (dtype_of_series looks at the first value of the column)."""
    vals = [d for d in per_batch if d != "empty"]
    if not vals:
        return "empty"
    if len(set(vals)) == 1:
        return vals[0]
    if "float64" in vals and all(d == "float64" or d.startswith(("int", "uint")) for d in vals):
        return "float64"
    if vals[0] in ("string", "mixed"):
        return "mixed"
    return vals[0]


def parquet_problems(p, spec, dims, batch_rows=PARQUET_BATCH_ROWS):
    """check_unit_file's problems of a parquet file read by record batch (request space--8): the column names and
    dtypes from the batches (combine_dtypes), nulls and the declared order per batch (each batch compared with the
    last row of the one before), the row count from the metadata. Memory: one batch, not the file."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    with open(p, "rb") as fh:
        pf = pq.ParquetFile(fh)
        n_rows = pf.metadata.num_rows
        star = len(spec.columns) == 1 and spec.columns[0].name == "*"
        got, per, nulls, keys_, prev, ordered = None, {}, set(), None, None, True
        batches = pf.iter_batches(batch_size=batch_rows) if n_rows else iter([pf.schema_arrow.empty_table()])
        for b in batches:
            df = _arrow_to_pandas(b if isinstance(b, pa.Table) else pa.Table.from_batches([b]))
            if got is None:
                got = [str(c) for c in df.columns]
                keys_ = _order_keys(spec, df.columns)
            for c in spec.columns:
                if star or c.name not in df.columns:
                    continue
                per.setdefault(c.name, []).append(schema.dtype_of_series(df[c.name]))
                if not c.nullable and c.dtype in ("string",) and df[c.name].isna().any():
                    nulls.add(c.name)
            if keys_ and ordered and len(df):
                part = df[keys_[0]] if prev is None else pd.concat([prev, df[keys_[0]]], ignore_index=True)
                ordered = _in_order(part, *keys_)
                prev = df[keys_[0]].iloc[[-1]]
            del df
    probs = schema.validate_columns(got or [], {k: combine_dtypes(v) for k, v in per.items()}, nulls, spec)
    want = _rows_declared(spec, dims)
    if want is not None and n_rows != want:
        probs.append(f"{n_rows} rows, declared {spec.rows} = {want}")
    if not ordered:
        probs.append(f"rows are not in the declared order {[c.name for c in spec.columns if c.order]}")
    return probs


def _whole_frame_problems(p, spec, dims):
    """The parquet problems of check_unit_file read whole (the rule before request space--8; parquet_batches)."""
    df = pd.read_parquet(p)
    probs = schema.validate_frame(df, spec)
    want = _rows_declared(spec, dims)
    if want is not None and len(df) != want:
        probs.append(f"{len(df)} rows, declared {spec.rows} = {want}")
    keys_ = _order_keys(spec, df.columns)
    if keys_ and not df.empty and not _in_order(df, *keys_):
        probs.append(f"rows are not in the declared order {[c.name for c in spec.columns if c.order]}")
    return probs


def c_parquet_batches(ctx=None):
    """Request space--8: parquet_problems by record batch (batches of 1, 2, 3 and 5 rows and the default) gives the
    problems of the whole-frame rule on toy files with planted problems: rows out of order across batches, NaN
    before a value in a descending order column, an int column with a null in one batch only (float64 as a whole),
    a string column with a null in the last batch, a float column declared int, a list of floats after batches
    with no value, an undeclared column, a row count against a declared size, an empty file; and two files with no
    problem: the clean file (negative control) and a list column with no value in its first batches."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    C, F = schema.Col, schema.FileSpec
    cols = (C("g", "int64", "key", "t", order="asc"), C("v", "float64", "value", "t", order="desc"),
            C("n", "int64", "value", "t"), C("s", "string", "label", "t"), C("ls", "list<int32>", "value", "t"))
    spec = F(path="toy/t.parquet", stage="toy", package="contract", kind="parquet", definition="t", columns=cols,
             keys=("g",), rows="G")
    dims = common.Dims(G=8, N=0, L=0, D=0, DR=0, P=0, NP=0, VP=0, K=0)
    good = {"g": [0, 0, 1, 1, 2, 2, 3, 3], "v": [2.0, 1.0, 5.0, np.nan, 3.0, 3.0, 1.0, 0.0],
            "n": [1, 2, 3, 4, 5, 6, 7, 8], "s": list("abcdefgh"), "ls": [[], [], [], [1], [2, 3], [], [4], [5]]}
    lsf = [None, None, None, [1.5], [2.0], [], [4.0], [5.0]]
    cases = [("clean", good, False), ("list empty in the first batches", dict(good, ls=[None] * 3 + good["ls"][3:]),
                                     False),
             ("order across a boundary", dict(good, g=[0, 0, 1, 1, 2, 1, 3, 3]), True),
             ("NaN before a value (desc)", dict(good, v=[2.0, 1.0, np.nan, 5.0, 3.0, 3.0, 1.0, 0.0]), True),
             ("int with nulls in one batch", dict(good, n=[1, 2, 3, 4, 5, None, 7, 8]), True),
             ("string null in the last batch", dict(good, s=list("abcdefg") + [None]), True),
             ("float declared int", dict(good, n=[float(x) for x in good["n"]]), True),
             ("list of floats after empty batches", dict(good, ls=lsf), True),
             ("columns", {"v": good["v"], "g": good["g"], "x": good["n"], "s": good["s"], "ls": good["ls"]}, True),
             ("rows", {k: v[:6] for k, v in good.items()}, True), ("empty", {k: [] for k in good}, True)]
    probs, n, n_planted = [], 0, 0
    tmp = tempfile.mkdtemp(prefix="tm_pqb_")
    try:
        for name, data, planted in cases:
            p = os.path.join(tmp, "t.parquet")
            if name == "empty":
                tb = pa.table({"g": pa.array([], pa.int64()), "v": pa.array([], pa.float64()),
                               "n": pa.array([], pa.int64()), "s": pa.array([], pa.string()),
                               "ls": pa.array([], pa.list_(pa.int32()))})
            else:
                lt = pa.list_(pa.float64() if data["ls"] is lsf else pa.int32())
                tb = pa.table({k: (pa.array(v, lt) if k == "ls" else v) for k, v in data.items()})
            pq.write_table(tb, p, row_group_size=3)
            want = _whole_frame_problems(p, spec, dims)
            n_planted += bool(want)
            if bool(want) != planted:
                probs.append(f"{name}: whole-frame problems {want}, planted {planted}")
            for bs in (1, 2, 3, 5, PARQUET_BATCH_ROWS):
                n += 1
                got = parquet_problems(p, spec, dims, batch_rows=bs)
                if got != want:
                    probs.append(f"{name}, batches of {bs}: {got} != {want}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return verdict(probs, counted=f"; {len(cases)} toy files ({n_planted} with planted problems), {n} batched reads "
                                  f"equal to the whole-frame rule")


def check_unit_file(out, rel, spec, dims):
    """Problems of one file against its FileSpec (tables: columns, dtypes, rows; arrays: axes, dtype; json: keys).
    CSV / TSV dtypes are compared by family (text_dtype_ok); parquet and npy exactly. Parquet files are read by record
    batch (parquet_problems), CSV / TSV whole."""
    p = os.path.join(out, *rel.split("/"))
    probs = []
    if spec.kind == "parquet":
        probs += parquet_problems(p, spec, dims)
    elif spec.kind in ("csv", "tsv"):
        df = read_text_table(p, spec)
        probs += text_frame_problems(df, spec)
        want = _rows_declared(spec, dims)
        if want is not None and len(df) != want:
            probs.append(f"{len(df)} rows, declared {spec.rows} = {want}")
        keys_ = _order_keys(spec, df.columns)
        if keys_ and not df.empty and not _in_order(df, *keys_):
            probs.append(f"rows are not in the declared order {[c.name for c in spec.columns if c.order]}")
    elif spec.kind == "npy":
        arr = np.load(p, mmap_mode="r")
        probs += schema.check_array_shape(spec, tuple(arr.shape), arr.dtype, out)
        common.close_memmap(arr)
    elif spec.kind == "json":
        probs += check_json_file(p, spec)[0]
    return [f"{rel}: {x}" for x in probs]


def c_schema_complete(out):
    sch = schema.load()
    probs, legacy = [], []
    dims = None
    try:
        dims = common.dims_for_plan(out)
    except Exception:  # noqa: BLE001
        dims = common.REAL_DIMS
    files = out_files(out)
    by_stage = {}
    n_checked = 0
    for rel, _b in files:
        st = stage_of_file(rel)
        if st == "":
            if rel in RUNNER_FILES:
                continue
            try:
                spec = schema.spec_for(rel)
            except schema.SchemaError as e:
                probs.append(str(e))
                continue
            if spec is None:
                probs.append(f"{rel}: a top-level file no FileSpec declares (HD-C12)")
                continue
            n_checked += 1
            probs += check_unit_file(out, rel, spec, dims)
            continue
        by_stage.setdefault(st, []).append(rel)
    conv = [s for s in common.active_stages() if common.is_converted(s)]
    for st, rels in sorted(by_stage.items()):
        specs = schema.specs_for_stage(st)
        if st in conv:
            for rel in rels:
                hits = [s for s in sch.specs if schema._rx(s.path).match(rel)]
                if len(hits) != 1:
                    probs.append(f"{rel}: matched by {len(hits)} FileSpecs")
                    continue
                n_checked += 1
                probs += check_unit_file(out, rel, hits[0], dims)
            from tahoemap import cli
            ns = argparse.Namespace(**read_options(out))
            for s in specs:
                if s.required and "*" not in s.path and "{" not in s.path and cli._when_met(ns, s.when) \
                        and not os.path.exists(os.path.join(out, *s.path.split("/"))):
                    probs.append(f"{s.path}: declared, required, missing")
        else:
            declared = [r for r in rels if any(schema._rx(s.path).match(r) for s in sch.specs)]
            for rel in declared:
                spec = schema.spec_for(rel)
                n_checked += 1
                probs += check_unit_file(out, rel, spec, dims)
            if len(rels) > len(declared):
                legacy.append(f"{st}: {len(rels) - len(declared)} files of a legacy stage")
    return verdict(probs, legacy, counted=f"; {len(files)} files, {n_checked} checked against FileSpecs, "
                   f"{len(conv)} converted stages")


def read_options(out):
    """The options in force of a finished run, as far as its files say: run_options.json, then stamp options."""
    opts = {}
    for f in sorted(glob.glob(os.path.join(out, "stages", "*.json"))):
        try:
            with open(f, encoding="utf-8") as fh:
                opts.update((json.load(fh) or {}).get("options") or {})
        except (OSError, ValueError):
            pass
    try:
        with open(os.path.join(out, "run_options.json"), encoding="utf-8") as fh:
            opts.update(json.load(fh))
    except (OSError, ValueError):
        pass
    opts["out"] = out
    return opts


def _twin_due(out, spec):
    """Whether the run had to write the twin unit `spec` (request space--5): a FileSpec with `when` is due only when
    the run's options meet it (cli._when_met, as schema_complete), one with required False and no `when` never."""
    if spec.when:
        from tahoemap import cli
        return cli._when_met(argparse.Namespace(**read_options(out)), spec.when)
    return bool(spec.required)


def c_twins(out):
    sch = schema.load()
    probs, due, n, n_optional = [], 0, 0, 0
    for brief, stage, unit, twin in TWIN_NAMES:
        if not common.is_converted(stage):
            continue
        due += 1
        path, _, col = unit.partition(":")
        spec = next((s for s in sch.specs if s.path == path), None)
        if spec is None:
            probs.append(f"{brief}: {path} has no FileSpec")
            continue
        c = next((x for x in spec.columns if x.name == col), None) if col else (spec.columns[0] if spec.columns
                                                                                else None)
        tw = twin if col else twin.rsplit("/", 1)[-1]
        if c is None or (c.twin_of != tw and c.twin_of != twin):
            probs.append(f"{brief}: {unit} is not declared with twin_of {twin}")
    for s in sch.specs:
        if not common.is_converted(s.stage) if s.stage else True:
            continue
        for c in s.columns:
            if not c.twin_of:
                continue
            n += 1
            if s.kind == "npy":
                folder = s.path.rsplit("/", 1)[0]
                a = os.path.join(out, *s.path.split("/"))
                b = os.path.join(out, *(c.twin_of if "/" in c.twin_of else f"{folder}/{c.twin_of}").split("/"))
                if not os.path.exists(a) and os.path.exists(b) and not _twin_due(out, s):
                    n_optional += 1
                elif os.path.exists(a) != os.path.exists(b):
                    probs.append(f"{s.path}: twin and corrected unit not both present")
                elif os.path.exists(a):
                    x, y = np.load(a, mmap_mode="r"), np.load(b, mmap_mode="r")
                    if x.shape != y.shape:
                        probs.append(f"{s.path}: shape {x.shape}, its corrected unit {y.shape}")
                    common.close_memmap(x)
                    common.close_memmap(y)
    if not due and not n:
        return "SKIP", (f"no stage of TWIN_NAMES is converted yet ({len(TWIN_NAMES)} units due with effects, tensor "
                        "and comparisons)")
    return verdict(probs, counted=f"; {due} TWIN_NAMES units due, {n} twin units declared, {n_optional} optional "
                                  f"twin files not written (FileSpec when not met or required False)")


def c_keys_output(out):
    if not common.is_converted("effects"):
        return "SKIP", "effects is not converted (package core): the run has no key tables"
    probs = []
    for ent, rel in keys.KEY_FILES.items():
        p = os.path.join(out, *rel.split("/"))
        if not os.path.exists(p):
            probs.append(f"{rel} missing")
            continue
        df = pd.read_parquet(p)
        idx = df.columns[0]
        if not np.array_equal(df[idx].to_numpy(), np.arange(len(df))):
            probs.append(f"{rel}: index {idx} is not 0..n-1")
        tg = [c for c in df.columns if c.endswith("_tie_group")]
        ts = [c for c in df.columns if c.endswith("_tie_size")]
        if tg and ts:
            g, sz = df[tg[0]].to_numpy(), df[ts[0]].to_numpy()
            for first in np.unique(g[g >= 0]):
                if (g == first).sum() != sz[g == first][0] or first not in np.flatnonzero(g == first):
                    probs.append(f"{rel}: tie group {first} does not match a recount")
                    break
        if "reads_total" in df.columns and "data_digest" in df.columns and ent in ("gene", "line", "plate", "drug"):
            r = df.reads_total.to_numpy()
            if np.any(np.diff(r) > 0):
                probs.append(f"{rel}: rows not sorted by reads_total descending")
    return verdict(probs, counted=f"; {len(keys.KEY_FILES)} key tables")


def c_flags_in_outputs(out):
    reg = flags.registry()
    probs, legacy, n = [], [], 0
    for rel, _b in out_files(out):
        if "/flags/" not in rel:
            continue
        fid = os.path.basename(rel)
        fid = fid[:-len("_record.parquet")] if fid.endswith("_record.parquet") else fid.rsplit(".", 1)[0]
        n += 1
        if fid not in reg:
            (probs if common.is_converted(stage_of_file(rel) or "build") else legacy).append(
                f"{rel}: flag id {fid} is not in the registry")
    conv = [s for s in common.active_stages() if common.is_converted(s)]
    for s in schema.load().specs:
        if s.stage not in conv or s.kind not in ("parquet", "csv"):
            continue
        # a flag-role column with label_field set holds labels, not flag ids (contract 5.3: legacy flag-role units
        # holding masked label lists, such as failed_wells.csv sample / plate / drug)
        fdef = {c.name: str(c.definition) for c in s.columns if c.role == "flag" and c.dtype == "string"
                and not c.label_field}
        fcols = list(fdef)
        p = os.path.join(out, *s.path.split("/"))
        if not fcols or "*" in s.path or not os.path.exists(p):
            continue
        df = pd.read_parquet(p, columns=fcols) if s.kind == "parquet" else pd.read_csv(
            p, usecols=fcols, dtype=str, keep_default_na=False)
        for c in fcols:
            unknown = set()
            for v in df[c].dropna().unique():
                for fid in [x.strip() for x in str(v).split(";") if x.strip()]:     # '; '-joined lists (core--2)
                    n += 1
                    if fid not in reg:
                        unknown.add(fid)
            if not unknown:
                continue
            if fdef[c].startswith("legacy:"):            # a legacy unit (its definition says so): counted, LEGACY
                legacy.append(f"{s.path}:{c} (legacy unit): {len(unknown)} value(s) that are not registry flag ids, "
                              f"e.g. {sorted(unknown)[0]!r}")
            else:
                probs += [f"{s.path}:{c}: flag id {fid} is not in the registry" for fid in sorted(unknown)]
    legacy_tabs = [r for r, _ in out_files(out) if r.endswith((".csv", ".parquet"))
                   and not common.is_converted(stage_of_file(r) or "build") and stage_of_file(r)]
    if legacy_tabs:
        legacy.append(f"{len(legacy_tabs)} tables of legacy stages (their flag words are not registry ids yet)")
    return verdict(probs, legacy, counted=f"; {n} flag ids found, {len(reg)} in the registry")


SCAN_SKIP_ROLES = ("label", "xref", "run_fact")


DEFINITION_NAMES = ("BANNED_WORDS", "BANNED_SIGNS")     # the one definition of the A5 words (3.1.1)


def _module_text_hits(idents):
    """(problems, legacy) of part (b) of numeric_clean: docstrings and string constants of converted modules."""
    probs, legacy = [], []
    from tahoemap import cli
    idents = set(idents) | {f for o in cli.all_options() for f in o.flags} | {o.dest for o in cli.all_options()}
    idents |= set(xref_registry.NUMERIC_MODULES) | set(xref_registry.NON_NUMERIC_MODULES) | set(cli.ALIASES)
    idents |= {n.split(".")[-1] for n, _p, _c in module_files()}
    for name, path, conv in module_files():
        if not conv or name in legacy_named():
            continue
        tree = parse(path)
        dep = module_dict_keys(tree, "DEPRECATED")
        defs = top_def_names(tree)
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Constant) and isinstance(n.value, str)):
                continue
            hits = a5_hits(n.value, idents)
            if not hits:
                continue
            where = f"{name}:{getattr(n, 'lineno', 0)} {hits}"
            if name == "tahoemap.common" and defs.get(id(n)) in DEFINITION_NAMES:
                continue
            if defs.get(id(n)) in dep or n.value in dep:
                legacy.append(where)            # a deprecated name's e1e107c value, served until its users convert
            else:
                probs.append(where)
    return probs, legacy


def _launcher_text_hits():
    if os.name == "nt" or shutil.which("bash") is None:
        return []
    with tempfile.TemporaryDirectory() as d:
        rc, txt = _sh(["bash", os.path.join(REPO, "tahoe"), "help"], REPO,
                      {"TAHOE_VENV": os.path.join(d, "v"), "TAHOE_DATA": os.path.join(d, "d")})
    with open(os.path.join(REPO, "tahoe"), encoding="utf-8") as fh:
        says = [ln for ln in fh.read().splitlines() if re.search(r"\b(say|die|echo)\b", ln) or ln.startswith("#")]
    hits = a5_hits(txt) + a5_hits("\n".join(says))
    return [f"tahoe: {sorted(set(hits))}"] if hits else []


_XREF_ELEM = r"<(?P<tag>[a-zA-Z0-9]+)\b[^>]*\bclass=\"[^\"]*\btm-xref\b[^\"]*\"[^>]*>.*?</(?P=tag)>"


def xref_cut(text, kind, marks=()):
    """The text of a text-kind output without its cross-reference spans, as tests/compare_outputs._cut cuts them
    (1.6 part (a): xref values are quoted as stored; 5.6.4; request vault--2): the FileSpec's xref_text_marks
    (regexes), for html the elements of class `tm-xref`, for md / txt the lines starting `Cross-reference:` and the
    table columns whose header starts `Xref`. Every other line stays."""
    for rx in marks or ():
        text = re.sub(rx, "\x00", text)
    if kind == "html":
        text = re.sub(_XREF_ELEM, "\x00", text, flags=re.S)
    if kind in ("md", "txt", "console"):
        text = re.sub(r"(?m)^Cross-reference:.*$", "\x00", text)
        lines = text.split("\n")
        keep, drop = [], None
        for i, ln in enumerate(lines):
            if ln.lstrip().startswith("|"):
                cells = ln.strip().strip("|").split("|")
                nxt = lines[i + 1] if i + 1 < len(lines) else ""
                if drop is None and re.match(r"^\s*\|?\s*:?-{2,}", nxt or ""):
                    drop = [j for j, c in enumerate(cells) if c.strip().startswith("Xref")]
                if drop:
                    ln = "|" + "|".join(c for j, c in enumerate(cells) if j not in drop) + "|"
            else:
                drop = None
            keep.append(ln)
        text = "\n".join(keep)
    return text


def c_numeric_clean_xref_marks():
    """Request vault--2: the cut numeric_clean makes in text outputs (xref_cut) on toy texts: a banned word in an
    `Xref` column, a `Cross-reference:` line, a tm-xref element or a FileSpec mark is not scanned; the same word in
    any other line or column is; the cut equals tests/compare_outputs._cut with the xref marks where that exists."""
    word = "activated" if a5_hits("activated") else sorted(common.BANNED_WORDS)[0]
    md = (f"# Note\n\n| dd | z | Xref moa | Xref target |\n|---|---|---|---|\n| 1 | 0.5 | {word} text | X |\n\n"
          f"Cross-reference: annotation {word}\n\nQUOTE<<{word}>>\n")
    html = f"<p>z 0.5</p><span class=\"tm-xref\">{word}</span>"
    marks = (r"QUOTE<<[^>]*>>",)
    probs = []
    for kind, text in (("md", md), ("html", html)):
        if a5_hits(xref_cut(text, kind, marks)):
            probs.append(f"{kind}: hit inside the marks {a5_hits(xref_cut(text, kind, marks))}")
    for kind, text in (("md", md + f"\nline {word}\n"), ("md", md.replace("| 0.5 |", f"| {word} |")),
                       ("html", html + f"<p>{word}</p>")):
        if not a5_hits(xref_cut(text, kind, marks)):
            probs.append(f"{kind}: no hit outside the marks")
    co = _compare_outputs()
    n_eq = 0
    if co is not None and hasattr(co, "_cut"):
        for kind, text in (("md", md), ("html", html)):
            ref, _ = co._cut(text, marks, "Cross-reference:" if kind == "md" else "",
                             "tm-xref" if kind == "html" else "", "Xref" if kind == "md" else "")
            mine = xref_cut(text, kind, marks)
            if a5_hits(ref) != a5_hits(mine) or ref.replace("\x00", "").split() != mine.replace("\x00", "").split():
                probs.append(f"{kind}: the cut differs from compare_outputs._cut")
            else:
                n_eq += 1
    if probs:
        return "FAIL", "; ".join(probs)
    return "PASS", (f"toy md and html: '{word}' not scanned inside Xref columns, Cross-reference: lines, tm-xref "
                    f"elements and FileSpec marks, scanned outside (3 texts); {n_eq} cuts equal to compare_outputs")


def c_numeric_clean(out=None):
    idents = source_identifiers()
    sch = schema.load()
    idents |= {c.name for s in sch.specs for c in s.columns} | {s.path for s in sch.specs}
    probs, legacy = _module_text_hits(idents)
    for s in sch.specs:
        hits = a5_hits(s.definition, idents)
        if hits:
            probs.append(f"FileSpec {s.path}: {hits}")
    probs += _launcher_text_hits()
    for doc in ("docs/contract.md", "docs/flags.md"):          # the contract's own docs
        dp = os.path.join(REPO, *doc.split("/"))
        if os.path.exists(dp):
            with open(dp, encoding="utf-8") as fh:
                hits = a5_hits(fh.read(), idents)
            if hits:
                probs.append(f"{doc}: {hits}")
    n_files = 0
    if out:
        conv = [s for s in common.active_stages() if common.is_converted(s)]
        legacy_files = 0
        for rel, _b in out_files(out):
            st = stage_of_file(rel)
            if st and st not in conv:
                legacy_files += 1
                continue
            if rel in RUNNER_FILES:
                continue
            spec = schema.spec_for(rel)
            if spec is None:
                continue
            n_files += 1
            p = os.path.join(out, *rel.split("/"))
            roles = {c.name: c.role for c in spec.columns}
            stamp_stage_name = os.path.basename(rel)[:-5] if rel.startswith("stages/") else ""
            if spec.kind == "json":
                _, obj = check_json_file(p, spec)
                for k, v in json_leaves(obj):
                    role = next((roles[c] for c in roles if json_declared(k, v, [x for x in spec.columns
                                                                               if x.name == c])), "")
                    if role in SCAN_SKIP_ROLES:
                        continue
                    vals = v if isinstance(v, list) else [v]
                    for x in vals:
                        if isinstance(x, str) and a5_hits(x, idents):
                            where = f"{rel}:{k}: {a5_hits(x, idents)}"
                            legacy_stamp = stamp_stage_name and not common.is_converted(stamp_stage_name) \
                                and k.startswith("info.")
                            (legacy if legacy_stamp else probs).append(where)
            elif spec.kind in schema.TEXT_KINDS and spec.columns and spec.columns[0].role not in SCAN_SKIP_ROLES:
                with open(p, encoding="utf-8", errors="replace") as fh:
                    # xref spans (the FileSpec's marks, the fixed marks of its kind) are quoted source text, like
                    # the xref-role columns they come from (1.6 (a); request vault--2)
                    hits = a5_hits(xref_cut(fh.read(), spec.kind, getattr(spec, "xref_text_marks", ())), idents)
                if hits:
                    probs.append(f"{rel}: {hits}")
            elif spec.kind in ("parquet", "csv"):
                cols = [c.name for c in spec.columns if c.dtype == "string" and c.role not in SCAN_SKIP_ROLES]
                if cols:
                    df = pd.read_parquet(p, columns=cols) if spec.kind == "parquet" else pd.read_csv(p, usecols=cols)
                    for c in cols:
                        for v in df[c].dropna().astype(str).unique()[:100000]:
                            if a5_hits(v, idents):
                                probs.append(f"{rel}:{c}: {a5_hits(v, idents)}")
                                break
        if legacy_files:
            legacy.append(f"{legacy_files} files of legacy stages not scanned")
    return verdict(probs, legacy, counted=f"; {n_files} output files scanned")


def _json_unit_col(cols, path, value=None):
    """The Col of a JSON leaf: the declared name with the fewest '*' segments that matches it (a json-typed column
    also matches the keys below it)."""
    best = None
    ps = path.split(".")
    for c in cols:
        cs = c.name.split(".")
        if (len(cs) == len(ps) or (c.dtype == "json" and len(cs) < len(ps))) \
                and all(a == "*" or a == b for a, b in zip(cs, ps)):
            w = sum(1 for a in cs if a == "*") + (len(ps) - len(cs))
            if best is None or w < best[0]:
                best = (w, c)
    return best[1] if best else None


def _legacy_unit(rel, name, json_key=False, value=None):
    """True when the unit (a table column, or a JSON key) is declared with a definition that starts with 'legacy:',
    as c_identifiers_schema judges it (request core--2)."""
    try:
        spec = schema.spec_for(rel)
    except schema.SchemaError:
        return False
    if spec is None:
        return False
    col = _json_unit_col(spec.columns, name, value) if json_key else next(
        (c for c in spec.columns if c.name == name), None)
    return col is not None and str(col.definition).startswith("legacy:")


def c_identifiers_out(out):
    allow = source_identifiers()
    probs, legacy, n = [], [], 0
    conv = [s for s in common.active_stages() if common.is_converted(s)]
    legacy_files = 0
    for rel, _b in out_files(out):
        st = stage_of_file(rel)
        if st and st not in conv:
            legacy_files += 1
            continue
        p = os.path.join(out, *rel.split("/"))
        names = []
        if rel.endswith(".json"):
            try:
                with open(p, encoding="utf-8") as fh:
                    obj = json.load(fh)
            except (OSError, ValueError):
                continue
            stamp_legacy = rel.startswith("stages/") and not common.is_converted(os.path.basename(rel)[:-5])
            for k, v in json_leaves(obj):
                leg = (stamp_legacy and k.startswith("info.")) or _legacy_unit(rel, k, json_key=True, value=v)
                for seg in k.split("."):
                    names.append((seg, leg))
        elif rel.endswith(".parquet"):
            import pyarrow.parquet as pq
            names = [(c, _legacy_unit(rel, c)) for c in pq.read_schema(p).names]
        elif rel.endswith(".csv"):
            names = [(str(c), _legacy_unit(rel, str(c))) for c in pd.read_csv(p, nrows=0).columns]
        for nm, leg in names:
            n += 1
            if nm in allow:
                continue
            hits = identifier_hits(nm)
            if hits:
                (legacy if leg else probs).append(f"{rel}: {nm!r} {hits}")
    if legacy_files:
        legacy.append(f"{legacy_files} files of legacy stages not scanned")
    return verdict(probs, sorted(set(legacy)), counted=f"; {n} names")


def c_legacy_units(out=None):
    units = [f"{s.path}:{c.name} ({c.definition[:60]})" for s in schema.load().specs for c in s.columns
             if str(c.definition).startswith("legacy:")]
    if units:
        return "LEGACY", f"{len(units)} legacy unit(s): " + "; ".join(units[:20])
    return "PASS", "0 legacy units"


STAMP_KEYS = ("stage", "version", "contract", "finished", "minutes", "peak_rss_mb", "peak_private_gb", "options",
              "vehicle", "inputs", "flags_mode", "skipped", "info")


def c_stamps(out):
    from tahoemap import cli
    probs, n = [], 0
    stamps = {}
    for f in sorted(glob.glob(os.path.join(out, "stages", "*.json"))):
        with open(f, encoding="utf-8") as fh:
            stamps[os.path.basename(f)[:-5]] = json.load(fh)
    try:
        with open(os.path.join(out, "run_options.json"), encoding="utf-8") as fh:
            remembered = json.load(fh)
    except (OSError, ValueError):
        remembered = {}
    ro, rec = cli.result_options(), cli.recorded_options()
    build_info = (stamps.get("build") or {}).get("info") or {}
    for st, d in stamps.items():
        n += 1
        miss = [k for k in STAMP_KEYS if k not in d]
        if miss:
            probs.append(f"{st}: keys missing {miss}")
            continue
        if d["stage"] != st or d["contract"] != common.CONTRACT:
            probs.append(f"{st}: stage {d['stage']!r}, contract {d['contract']!r}")
        want = set(ro.get(st, ())) | set(rec.get(st, ()))
        if set(d["options"]) != want:
            probs.append(f"{st}: options {sorted(d['options'])} != RESULT and RECORDED {sorted(want)}")
        for k, v in remembered.items():
            if k in ro.get(st, ()) and d["options"].get(k) != v:
                probs.append(f"{st}: option {k} = {d['options'].get(k)!r}, in force {v!r}")
        if st == "build":
            if d["vehicle"] is not None:
                probs.append("build: vehicle is not null")
        elif not (isinstance(d["vehicle"], dict) and set(d["vehicle"]) == {"rule", "value", "matched", "n_labels"}):
            probs.append(f"{st}: vehicle record {d['vehicle']!r}")
        if set(d["flags_mode"]) != {"flags", "thresholds"}:
            probs.append(f"{st}: flags_mode {d['flags_mode']}")
        reads = [cli.active_name(r) for r in common.STAGE_READS.get(common.LEGACY_STAGES.get(st, st) if st not in
                                                                     common.STAGE_READS else st, ())]
        for r in reads:
            if r in stamps and (d["inputs"].get(r) or {}).get("version") != stamps[r].get("version"):
                probs.append(f"{st}: inputs.{r}.version {(d['inputs'].get(r) or {}).get('version')} != "
                             f"{stamps[r].get('version')}")
        if "build" in d["inputs"]:
            for k in common.BUILD_RECORD_KEYS:
                if k in build_info and d["inputs"]["build"].get(k) != build_info[k]:
                    probs.append(f"{st}: inputs.build.{k} {d['inputs']['build'].get(k)!r} != the build's "
                                 f"{build_info[k]!r}")
    if not stamps:
        probs.append("no stamps")
    return verdict(probs, counted=f"; {n} stamps")


RUN_FACT_TOP = (".not_tahoe_input", ".job.pid", ".pipeline.lock", "run.log", "console.log", "console.log.prev",
                "download.log")
RERUN_TIMEOUT = 3600


def _run_command(out):
    """The options of the pipeline command that made OUT (first '===== tahoemap run' line of run.log):
    {--data, --reference-cache, --truth, --dims, ...: value}; {} when absent."""
    import shlex
    try:
        with open(os.path.join(out, "run.log"), encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if line.startswith("===== tahoemap run "):
                    toks = shlex.split(line[len("===== tahoemap run "):].split(" started ")[0])
                    res, i = {}, 0
                    while i < len(toks):
                        if toks[i].startswith("--"):
                            if i + 1 < len(toks) and not toks[i + 1].startswith("--"):
                                res[toks[i]] = toks[i + 1]
                                i += 2
                                continue
                            res[toks[i]] = True
                        i += 1
                    return res
    except OSError:
        pass
    return {}


def _rerun(out_copy, src_out, extra, log):
    """Runs `python -m tahoemap run` on a copy of a finished run with the data, cache and truth of the command that
    made it, --offline and the test memory; extra: the stage range and options. Returns (exit code, seconds)."""
    cmd0 = _run_command(src_out)
    mem = min(common.memory_gb_default(), float(os.environ.get("TAHOEMAP_TEST_MEMORY_GB", "6") or 6))
    cmd = [sys.executable, "-m", "tahoemap", "run", "--out", out_copy, "--offline", "--memory-gb", f"{mem:g}"]
    for k in ("--data", "--reference-cache", "--truth"):
        if isinstance(cmd0.get(k), str):
            cmd += [k, cmd0[k]]
    cmd += list(extra)
    t0 = time.time()
    ev = dict(os.environ, PYTHONPATH=REPO + os.pathsep + os.environ.get("PYTHONPATH", ""))
    with open(log, "w", encoding="utf-8") as fh:
        fh.write(" ".join(cmd) + "\n")
        fh.flush()
        r = subprocess.run(cmd, cwd=REPO, stdout=fh, stderr=subprocess.STDOUT, env=ev, timeout=RERUN_TIMEOUT)
    return r.returncode, time.time() - t0


def _sha_manifest(root):
    """{OUT-relative path: (bytes, sha256)} of every file, the run-fact files at OUT's top left out."""
    res = {}
    for rel, size in out_files(root):
        if rel in RUN_FACT_TOP:
            continue
        h = hashlib.sha256()
        with open(os.path.join(root, *rel.split("/")), "rb") as fh:
            for blk in iter(lambda: fh.read(1 << 20), b""):
                h.update(blk)
        res[rel] = (size, h.hexdigest())
    return res


def _copy_out(out, dest):
    shutil.copytree(out, dest, symlinks=True)
    return dest


def _work_dir():
    base = os.environ.get("TAHOEMAP_TEST_WORKDIR") or None
    if base:
        os.makedirs(base, exist_ok=True)
    return tempfile.TemporaryDirectory(dir=base, prefix="tc_rerun_")


def c_xref_writes(out):
    """1.3: running the xref stage on a copy changes only files under xref/ and stages/xref.json (size and sha256 of
    every file before and after; run-fact files at OUT's top left out; run_options.json by content: its xref RESULT
    options unchanged)."""
    if not common.module_exists("xref"):
        return "SKIP", "the xref stage is not active: tahoemap/xref.py does not exist (package xref, round 5)"
    if not os.path.exists(os.path.join(out, "stages", "xref.json")):
        return verdict(["this run has no stamp stages/xref.json although the xref stage is active"])
    probs = []
    xdir = common.STAGE_DIRS["xref"] + "/"
    with _work_dir() as d:
        cp = _copy_out(out, os.path.join(d, "out"))
        before = _sha_manifest(cp)
        rc, sec = _rerun(cp, out, ["--from", "xref", "--to", "xref"], os.path.join(d, "xref_rerun.log"))
        if rc != 0:
            with open(os.path.join(d, "xref_rerun.log"), encoding="utf-8", errors="replace") as fh:
                probs.append(f"--from xref --to xref on a copy: exit {rc}: {fh.read()[-400:]}")
            return verdict(probs)
        after = _sha_manifest(cp)
        try:
            from tahoemap import cli
            allo = list(cli.GLOBAL_OPTIONS) + list(schema.load().options)
            xopts = sorted({o.dest for o in allo if "xref" in (getattr(o, "result", ()) or ())})
        except (ImportError, AttributeError):
            xopts = []
        ro = [read_json_file(os.path.join(r, "run_options.json")) for r in (out, cp)]
    act = common.active_stages()
    later = {f"stages/{st}.json" for st in act[act.index("xref") + 1:]}
    # cli clears the stamps of the stages after the one it runs (their inputs changed): a removal, not a write
    cleared = sorted(k for k in later if k in before and k not in after)
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k)
                     and not k.startswith(xdir) and k not in ("stages/xref.json", "run_options.json")
                     and k not in cleared)
    if changed:
        probs.append(f"the xref stage changed {len(changed)} file(s) outside xref/: {changed[:8]}")
    if ro[0] != ro[1]:
        diff = sorted(k for k in set(ro[0] or {}) | set(ro[1] or {}) if (ro[0] or {}).get(k) != (ro[1] or {}).get(k))
        bad = [k for k in diff if k in xopts or not xopts]
        if bad:
            probs.append(f"run_options.json: xref RESULT options changed: {bad}")
    n_x = sum(1 for k in after if k.startswith(xdir))
    return verdict(probs, counted=f"; {len(before)} files before, {len(after)} after, {n_x} under xref/, "
                   f"{len(cleared)} stamps of later stages cleared by cli; rerun {sec / 60:.1f} min")


def read_json_file(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _compare_outputs():
    p = os.path.join(HERE, "compare_outputs.py")
    if not os.path.exists(p):
        return None
    spec = importlib.util.spec_from_file_location("compare_outputs", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("compare_outputs", mod)
    spec.loader.exec_module(mod)
    return mod


AFTER_EFFECTS = ("tables", "embed", "relations", "graph", "comparisons")


def c_numeric_beside_xref(out):
    """1.3: a copy of a finished run with reference/ (and xref/ when the xref stage is active) present reruns
    --from tables --to comparisons; every numeric output of a converted stage equals the original
    (compare_outputs mode 'same', run facts excluded). Legacy numeric stages are rerun and named (LEGACY)."""
    conv = [s for s in AFTER_EFFECTS if common.is_converted(s)]
    if not conv:
        return "SKIP", "no numeric stage after effects is converted yet (tables, round 3)"
    co = _compare_outputs()
    if co is None:
        return "SKIP", "tests/compare_outputs.py (harness) is missing"
    need = [common.STAGE_DIRS["reference"]] + ([common.STAGE_DIRS["xref"]] if common.module_exists("xref") else [])
    absent = [d for d in need if not os.path.isdir(os.path.join(out, d))]
    if absent:
        return verdict([f"the run holds no {', '.join(absent)}: the rerun beside the cross-references needs them"])
    probs, legacy = [], []
    with _work_dir() as d:
        cp = _copy_out(out, os.path.join(d, "out"))
        rc, sec = _rerun(cp, out, ["--from", "tables", "--to", "comparisons"], os.path.join(d, "rerun.log"))
        if rc != 0:
            with open(os.path.join(d, "rerun.log"), encoding="utf-8", errors="replace") as fh:
                return verdict([f"--from tables --to comparisons on a copy: exit {rc}: {fh.read()[-400:]}"])
        rep = co.compare(out, cp, "same", stages=conv)
    if not rep.ok():
        probs.append("numeric outputs differ beside reference/ and xref/: " + rep.text()[:1500])
    act = common.active_stages()
    numeric = set(AFTER_EFFECTS) | {common.LEGACY_STAGES.get(s, s) for s in AFTER_EFFECTS}
    legacy = [f"{s} is legacy: rerun, not compared" for s in act if s in numeric and not common.is_converted(s)]
    counts = ", ".join(f"{k} {v}" for k, v in rep.counts().items() if v)
    return verdict(probs, legacy, counted=f"; compared {', '.join(conv)} ({counts}); reference/"
                   f"{' and xref/' if len(need) > 1 else ''} present; rerun {sec / 60:.1f} min")


def _lookup_args(out):
    g = pd.read_csv(os.path.join(out, "atlas", "effects", "genes.csv"), nrows=2)
    dd = pd.read_csv(os.path.join(out, "atlas", "effects", "drugdose.csv"), nrows=1)
    ln = pd.read_csv(os.path.join(out, "atlas", "effects", "lines.csv"), nrows=1)
    g1, g2 = str(g["symbol"].iloc[0]), str(g["symbol"].iloc[1])
    drug = str(dd["drug"].iloc[0])
    line = str(ln["cell_name"].iloc[0]) if "cell_name" in ln.columns else str(ln.iloc[0, 0])
    return [["gene", g1], ["drug", drug], ["line", line], ["pair", g1, g2], ["module", "1"], ["similar", drug],
            ["signature", "--up", f"{g1},{g2}"]]


def _manifest(out):
    res = {}
    for dp, dirs, fs in os.walk(out):
        for f in fs + dirs:
            p = os.path.join(dp, f)
            st = os.lstat(p)
            res[os.path.relpath(p, out)] = (st.st_size, st.st_mtime_ns) if f in fs else ("dir",)
    return res


def c_lookups_write_nothing(out):
    probs = []
    try:
        cases = _lookup_args(out)
    except (OSError, KeyError, ValueError, IndexError) as e:
        return "SKIP", f"no labels for the look-ups in this run ({type(e).__name__}: {e})"
    dossier = "dossier: runs once surfaces-base lands"
    if common.module_exists("surfaces"):
        cases += [["dossier", k, n] for k, n in (("gene", cases[0][1]), ("drug", cases[1][1]), ("line", cases[2][1]))]
        cases += [c + ["--json"] for c in cases if c[0] == "dossier"]
        dossier = "dossier: 3 kinds, with and without --json"
    before = _manifest(out)
    ev = {"PYTHONPATH": REPO + os.pathsep + os.environ.get("PYTHONPATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
    with tempfile.TemporaryDirectory() as cwd:
        for args in cases:
            rc, txt = _sh([sys.executable, "-m", "tahoemap"] + args + ["--out", out], cwd, ev, timeout=600)
            if rc != 0:
                probs.append(f"{' '.join(args)}: exit {rc}: {txt[-300:]}")
        left = os.listdir(cwd)
        if left:
            probs.append(f"look-ups wrote into the working folder: {left[:8]}")
    after = _manifest(out)
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    if changed:
        probs.append(f"look-ups changed {len(changed)} path(s) under OUT: {changed[:8]}")
    ro = "read-only copy: not run (root ignores file permissions)" if hasattr(os, "geteuid") and os.geteuid() == 0 \
        else ""
    if not ro:
        with tempfile.TemporaryDirectory() as d:
            cp = os.path.join(d, "out")
            shutil.copytree(out, cp, symlinks=True)
            for dp, dirs, fs in os.walk(cp):
                for f in fs:
                    os.chmod(os.path.join(dp, f), stat.S_IREAD)
                os.chmod(dp, stat.S_IREAD | stat.S_IEXEC)
            try:
                for args in cases[:3]:
                    rc, txt = _sh([sys.executable, "-m", "tahoemap"] + args + ["--out", cp], REPO, timeout=600)
                    if rc != 0:
                        probs.append(f"read-only copy: {' '.join(args)}: exit {rc}: {txt[-200:]}")
            finally:
                for dp, dirs, fs in os.walk(cp):
                    os.chmod(dp, stat.S_IRWXU)
                    for f in fs:
                        os.chmod(os.path.join(dp, f), stat.S_IRUSR | stat.S_IWUSR)
        ro = "read-only copy: 3 look-ups"
    return verdict(probs, counted=f"; {len(cases)} look-ups, {len(before)} paths unchanged; {ro}; {dossier}")


# The lists compiled for this suite (brief 3.6, 50-reference-xref 1.3): the files of tahoemap/data, and the name
# patterns of e1e107c (tlib.PROTEASOME_RE / PROTEASOME_EXCLUDE: the proteasome rule; atlas_core.NOISE_RNA_RE).
SUITE_LIST_FILES = ("control_sets.json", "drug_classes.json")
SUITE_LIST_NAMES = ("PROTEASOME_RE", "PROTEASOME_EXCLUDE", "NOISE_RNA_RE")
# converted modules that define the gated readers (mechanisms.suite_rules(opts), xref_parts.effects.suite_sets(opts))
SUITE_LIST_GATES = ("tahoemap.mechanisms", "tahoemap.xref_parts.effects")
# declarations that name the files without reading them
SUITE_LIST_DECLARATIONS = ("tahoemap.xref_registry",)
# e1e107c output files built from the suite lists (validate: the 19 sets, 2 opposite pairs, 5 line controls of
# control_sets.json; module labels from them; drug_moa from drug_classes.json 'tahoe_moa_classes')
LEGACY_SUITE_OUTPUTS = {"validate": ("validation/control_sets.csv", "validation/opposite_pairs.csv",
                                     "validation/line_controls.csv", "validation/module_enrichment.csv",
                                     "validation/module_labels.csv", "validation/drug_moa.csv")}


def suite_list_reads(tree, legacy):
    """[(line, spelling)] by which a module reads a suite list: a literal naming a suite-list file as a path (no
    whitespace), a use of a name pattern of SUITE_LIST_NAMES (its definition left out), and (legacy modules) an import
    of tahoemap.mechanisms, the e1e107c reader of drug_classes.json."""
    ds = docstring_ids(tree)
    res = []
    for n in ast.walk(tree):
        line = getattr(n, "lineno", 0)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in ds:
            v = n.value
            if not re.search(r"\s", v) and any(v == f or v.endswith(("/" + f, "\\" + f, ":" + f))
                                                for f in SUITE_LIST_FILES):
                res.append((line, f"names {v!r}"))
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in SUITE_LIST_NAMES:
            res.append((line, f"uses {n.id}"))
        elif isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and n.attr in SUITE_LIST_NAMES:
            res.append((line, f"uses {n.attr}"))
        elif legacy and isinstance(n, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in n.names]
            mod = getattr(n, "module", None) or ""
            if "mechanisms" in names or mod.endswith("mechanisms") or any(x.endswith(".mechanisms") for x in names):
                res.append((line, "imports mechanisms (reads drug_classes.json)"))
    return res


def suite_list_readers():
    """(problems of converted modules, {legacy module: [spellings]}) of the static scan."""
    probs, legacy = [], {}
    for name, path, conv in module_files():
        if name.startswith("tahoemap.schema_parts") or name in SUITE_LIST_DECLARATIONS:
            continue
        strict = conv and name not in legacy_named()
        hits = suite_list_reads(parse(path), not strict)
        if not hits:
            continue
        if strict and name not in SUITE_LIST_GATES:
            probs += [f"{name}:{ln} {w} (suite lists are read only through mechanisms.suite_rules / "
                      "xref_parts.effects.suite_sets)" for ln, w in hits]
        elif not strict:
            legacy[name] = [f"{ln} {w}" for ln, w in hits]
    return probs, legacy


def c_lists_code(out=None):
    probs, legacy = suite_list_readers()
    leg = [f"{m} ({len(h)}: {'; '.join(h[:2])})" for m, h in sorted(legacy.items())]
    return verdict(probs, leg, counted=f"; {len(legacy)} legacy readers of the suite lists")


def _suite_unit(col):
    """True when a Col's definition or rule names a suite list (its values come from one)."""
    text = " ".join(str(getattr(col, k, "") or "") for k in ("definition", "label_rule", "name"))
    return "suite_list" in text or any(f in text for f in SUITE_LIST_FILES)


def _nonempty(series):
    s = series.dropna()
    if s.dtype == object:
        s = s[s.astype(str).str.len() > 0]
    elif s.dtype == bool:
        s = s[s]
    return len(s)


def _lists_off_files(out, suite, conv, specs=None):
    """(problems, files of when='with_suite_lists' FileSpecs, units checked) of a run made without the option."""
    probs, n_when, n_units = [], 0, 0
    for rel, _b in out_files(out):
        base = os.path.basename(rel)
        if "/flags/" in rel and any(base == fid + ".npy" or base.startswith(fid + "_") or base.startswith(fid + ".")
                                    for fid in suite):
            probs.append(f"{rel}: a suite-list flag in a run without --with-suite-lists")
        try:
            spec = schema.spec_for(rel, specs)
        except schema.SchemaError:
            spec = None
        if spec is None:
            continue
        if getattr(spec, "when", "") == "with_suite_lists":
            n_when += 1
            probs.append(f"{rel}: FileSpec {spec.path} has when='with_suite_lists', in a run without the option")
            continue
        st = stage_of_file(rel)
        cols = [c for c in spec.columns if _suite_unit(c) or c.role == "flag"]
        if st not in conv or spec.kind not in ("parquet", "csv") or not cols:
            continue
        p = os.path.join(out, *rel.split("/"))
        try:
            df = pd.read_parquet(p) if spec.kind == "parquet" else pd.read_csv(p, keep_default_na=False)
        except (OSError, ValueError) as e:
            probs.append(f"{rel}: cannot be read ({e})")
            continue
        for c in cols:
            if c.name not in df.columns:
                continue
            n_units += 1
            if _suite_unit(c) and _nonempty(df[c.name]):
                probs.append(f"{rel}:{c.name}: {_nonempty(df[c.name])} value(s) from a suite list without the option")
            if c.role == "flag" and df[c.name].dtype == object and suite:
                ids = {x for v in df[c.name].astype(str) for x in v.split(";") if x}
                bad = sorted(ids & set(suite))
                if bad:
                    probs.append(f"{rel}:{c.name}: suite-list flag ids {bad[:4]}")
    return probs, n_when, n_units


def lists_off_controls():
    """Negative controls of lists_off_on: a toy run folder holding a file of a when='with_suite_lists' FileSpec, a
    converted table with a suite-list column filled and a suite-list flag file; a converted module naming a suite-list
    file. Each must be reported."""
    probs = []
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "tables", "flags"))
        pd.DataFrame({"x": [1]}).to_parquet(os.path.join(d, "tables", "suite.parquet"))
        pd.DataFrame({"col": [0, 1], "cls": ["", "kinase"]}).to_parquet(os.path.join(d, "tables", "t.parquet"))
        np.save(os.path.join(d, "tables", "flags", "zz_suite_flag.npy"), np.zeros(2, bool))
        toy = [schema.FileSpec(path="tables/suite.parquet", stage="tables", package="contract", kind="parquet",
                               definition="toy", columns=(schema.Col("x", "int64", "xref", "toy"),),
                               when="with_suite_lists"),
               schema.FileSpec(path="tables/t.parquet", stage="tables", package="contract", kind="parquet",
                               definition="toy", columns=(schema.Col("col", "int64", "key", "toy"),
                                                          schema.Col("cls", "string", "xref", "class of "
                                                                     "tahoemap/data/drug_classes.json"))),
               schema.FileSpec(path="tables/flags/*.npy", stage="tables", package="contract", kind="npy",
                               definition="toy", columns=(schema.Col("*", "bool", "flag", "toy"),))]
        got, n_when, n_units = _lists_off_files(d, ["zz_suite_flag"], {"tables"}, toy)
    if n_when != 1 or len(got) < 3:
        probs.append(f"run control: {len(got)} problem(s) ({n_when} when-files), expected 3: {got}")
    src = "import os\nCONTRACT = '2.0.0'\nP = os.path.join('data', 'control_sets.json')\nx = T.NOISE_RNA_RE\n"
    if len(suite_list_reads(ast.parse(src), False)) < 2:
        probs.append("code control: a literal path of control_sets.json and NOISE_RNA_RE not both seen")
    return probs


def c_lists_off(out):
    opts = read_options(out)
    if opts.get("with_suite_lists"):
        return "SKIP", "this run was made with --with-suite-lists"
    probs, legacy = suite_list_readers()
    probs += lists_off_controls()
    act = common.active_stages()
    missing = [s for s in act if not os.path.exists(os.path.join(out, "stages", f"{s}.json"))]
    if missing:
        probs.append(f"stages without a stamp: {missing}")
    reg = flags.registry()
    suite = [fid for fid, e in reg.items() if e.source.startswith("suite_list:")]
    conv = {s for s in act if common.is_converted(s)}
    got, n_when, n_units = _lists_off_files(out, suite, conv)
    probs += got
    # legacy readers: the modules and the files of this run they built
    leg = []
    inv = {m: s for s, m in common.STAGE_MODULES.items()}
    present = {r for r, _b in out_files(out)}
    first = sorted(legacy, key=lambda m: (inv.get(m.split(".", 1)[1]) not in LEGACY_SUITE_OUTPUTS, m))
    for mod, hits in ((m, legacy[m]) for m in first):
        short = mod.split(".", 1)[1]
        st = inv.get(short)
        files = ""
        if st in LEGACY_SUITE_OUTPUTS:
            rows = []
            for f in LEGACY_SUITE_OUTPUTS[st]:
                if f in present:
                    try:
                        rows.append(f"{f} ({len(pd.read_csv(os.path.join(out, *f.split('/'))))} rows)")
                    except (OSError, ValueError, pd.errors.EmptyDataError):
                        rows.append(f"{f} (empty)")
            files = "; outputs from the suite lists: " + ", ".join(rows) if rows else ""
        elif st:
            n = sum(1 for r in present if stage_of_file(r) == st)
            files = f"; writes {common.STAGE_DIRS[st]}/ ({n} files in this run)"
        else:
            files = "; a library or look-up module (no stage folder of its own)"
        leg.append(f"{mod} [{'; '.join(hits[:2])}{' ...' if len(hits) > 2 else ''}]{files}")
    return verdict(probs, leg, counted=f"; {len(act)} active stages finished, {len(suite)} suite-list flags in the "
                   f"registry, {n_when} files of FileSpecs with when='with_suite_lists', {n_units} units of "
                   f"converted files checked, {len(legacy)} legacy readers")


def c_lists_on(out):
    """REVIEW-DATA-DOCS-147: --from xref --with-suite-lists on a copy: the suite-list files exist (FileSpecs with
    when='with_suite_lists'), their source columns name suite_list:<list>, and every later stage finishes."""
    if not common.module_exists("xref"):
        return "SKIP", "--from xref --with-suite-lists needs the xref stage (package xref, round 5)"
    if read_options(out).get("with_suite_lists"):
        return "SKIP", "this run was made with --with-suite-lists (the option-off half needs a run without it)"
    sch = schema.load()
    when = [sp for sp in sch.specs if getattr(sp, "when", "") == "with_suite_lists"]
    if not when:
        return verdict(["no FileSpec has when='with_suite_lists': the xref layer declares no suite-list file"])
    probs = []
    act = common.active_stages()
    later = act[act.index("xref"):]
    with _work_dir() as d:
        cp = _copy_out(out, os.path.join(d, "out"))
        t0 = time.time()
        rc, sec = _rerun(cp, out, ["--from", "xref", "--with-suite-lists"], os.path.join(d, "lists_on.log"))
        if rc != 0:
            with open(os.path.join(d, "lists_on.log"), encoding="utf-8", errors="replace") as fh:
                return verdict([f"--from xref --with-suite-lists on a copy: exit {rc}: {fh.read()[-400:]}"])
        for st in later:
            p = os.path.join(cp, "stages", f"{st}.json")
            if not os.path.exists(p) or os.path.getmtime(p) < t0:
                probs.append(f"{st} did not finish after --from xref --with-suite-lists")
        files = [rel for rel, _b in out_files(cp)]
        n_files = 0
        for sp in when:
            got = [r for r in files if schema.path_regex(sp.path).fullmatch(r)]
            n_files += len(got)
            if sp.required and not got:
                probs.append(f"no file of {sp.path} (when='with_suite_lists') after the run with the option")
            for r in got:
                if sp.kind in ("parquet", "csv") and any(c.name == "source" for c in sp.columns):
                    p = os.path.join(cp, *r.split("/"))
                    df = pd.read_parquet(p, columns=["source"]) if sp.kind == "parquet" else pd.read_csv(
                        p, usecols=["source"], keep_default_na=False)
                    bad = sorted({str(x) for x in df["source"] if not str(x).startswith("suite_list:")})
                    if bad:
                        probs.append(f"{r}: source values not labelled suite_list:<list>: {bad[:4]}")
        if n_files == 0:
            probs.append("--with-suite-lists wrote no file of a when='with_suite_lists' FileSpec (no effect)")
    return verdict(probs, counted=f"; {len(when)} FileSpecs with when='with_suite_lists', {n_files} files; "
                   f"{len(later)} stages from xref on finished; rerun {sec / 60:.1f} min")


def _path_vars(pattern):
    return sorted(set(re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)", pattern)))


def _format_path(pattern, values):
    """The path of an EXPLORER_PATHS pattern (f-string syntax: '{b // 100:02d}') with the variables bound."""
    return eval("f" + repr(pattern), {"__builtins__": {}}, dict(values))  # noqa: S307 - a declared pattern


def explorer_path_problems(paths, data_path, keys=(0, 7, 1234)):
    """Problems of links.data_path against the EXPLORER_PATHS record: for each kind and sample key the formatted
    pattern (the key bound to the pattern's variable, or to the variable of its 'b = col // 16' rule) must equal
    data_path(kind, key)."""
    probs, n = [], 0
    for kind, rec in sorted((paths.get("kinds") or {}).items()):
        pattern, keydef = rec[0], str(rec[1])
        names = _path_vars(pattern)
        if not names:
            samples = [None]
        elif "name" in keydef or names == ["name"]:
            samples = ["abc"]
        else:
            samples = list(keys)
        for k in samples:
            want = set()
            try:
                if not names:
                    want.add(pattern)
                else:
                    want.add(_format_path(pattern, {v: k for v in names}))
                    m = re.match(r"\s*([A-Za-z_]\w*)\s*=\s*(.+)$", keydef)
                    if m and isinstance(k, int):
                        lhs, rhs = m.group(1), m.group(2)
                        src = _path_vars("{" + rhs.replace(" ", "") + "}") or ["col"]
                        val = eval(rhs, {"__builtins__": {}}, {src[0]: k})  # noqa: S307
                        want.add(_format_path(pattern, {lhs: val}))
            except Exception as e:  # noqa: BLE001
                probs.append(f"kind {kind}: pattern {pattern!r} cannot be formatted ({type(e).__name__}: {e})")
                continue
            n += 1
            try:
                got = data_path(kind, k)
            except Exception as e:  # noqa: BLE001
                probs.append(f"kind {kind}: links.data_path({kind!r}, {k!r}) raised {type(e).__name__}: {e}")
                continue
            if str(got).replace("\\", "/") not in want:
                probs.append(f"kind {kind}: links.data_path({kind!r}, {k!r}) = {got!r}, the record gives "
                             f"{sorted(want)}")
    return probs, n


def _js_object(text):
    i, j = text.find("{"), text.rfind("}")
    if i < 0 or j < i:
        raise ValueError("no object literal")
    return json.loads(text[i:j + 1])


def _norm(x):
    return json.loads(json.dumps(x))


def c_explorer_paths(out=None):
    """LOOKUPS-EXPLORER-214: the path scheme is one record (EXPLORER_PATHS); links.data_path follows it; the
    explorer writes it into d/paths.js; the JS files hold no path pattern of their own (once explorer-app lands)."""
    probs = explorer_paths_controls()
    if probs:
        return verdict(probs)
    if "explorer-data" not in landed():
        return "SKIP", ("explorer-data has not landed (EXPLORER_PATHS in schema_parts/explorer_data.py); the 2 "
                        "negative controls of the comparison pass")
    try:
        rec = importlib.import_module("tahoemap.schema_parts.explorer_data").EXPLORER_PATHS
        links = importlib.import_module("tahoemap.links")
    except (ImportError, AttributeError) as e:
        return verdict([f"explorer-data landed, but {type(e).__name__}: {e}"])
    got, n = explorer_path_problems(rec, links.data_path)
    probs += got
    parts = [f"{n} paths of {len(rec.get('kinds') or {})} kinds checked against links.data_path"]
    if out and common.is_converted("explorer") and os.path.isdir(os.path.join(out, common.STAGE_DIRS["explorer"])):
        pj = [r for r, _b in out_files(out) if r.startswith(common.STAGE_DIRS["explorer"] + "/")
              and r.endswith("/d/paths.js")]
        if not pj:
            probs.append("the explorer output holds no d/paths.js")
        for r in pj:
            with open(os.path.join(out, *r.split("/")), encoding="utf-8") as fh:
                try:
                    obj = _js_object(fh.read())
                except ValueError as e:
                    probs.append(f"{r}: {e}")
                    continue
            if _norm(obj) != _norm(rec) and _norm(obj.get("paths", obj)) != _norm(rec):
                probs.append(f"{r} differs from EXPLORER_PATHS")
        parts.append(f"{len(pj)} d/paths.js")
    else:
        parts.append("d/paths.js: no converted explorer output in this run")
    if "explorer-app" in landed():
        fixed = set()
        for k, r in (rec.get("kinds") or {}).items():
            head = re.split(r"\{", r[0])[0]
            if "/" in head:
                fixed.add(head)
        jsdir = os.path.join(PKG, "explorer_app", "js")
        n_js = 0
        for f in sorted(glob.glob(os.path.join(jsdir, "*.js"))):
            n_js += 1
            with open(f, encoding="utf-8") as fh:
                text = fh.read()
            for lit in re.findall(r"""(['"`])((?:(?!\1).){1,40})\1""", text):
                if lit[1] in fixed:
                    probs.append(f"{os.path.basename(f)}: path pattern {lit[1]!r} of its own")
        parts.append(f"{n_js} JS files scanned")
    else:
        parts.append("JS scan: explorer-app has not landed")
    return verdict(probs, counted="; " + "; ".join(parts))


def explorer_paths_controls():
    """Negative controls of explorer_paths: a data_path that drops the bucket folder, or swaps a digit width, must be
    reported; the record's own formatter passes."""
    rec = {"kinds": {"g": ("g/{b // 100:02d}/{b:04d}.js", "b = col // 16", "data"),
                     "l": ("l/{line:02d}.js", "line", "data"), "xl": ("xr/l.js", "-", "data"),
                     "xs": ("xr/suite/{name}.js", "suite list name", "data")}}

    def good(kind, key):
        pat, keydef, _f = rec["kinds"][kind]
        v = _path_vars(pat)
        if not v:
            return pat
        if kind == "g":
            return _format_path(pat, {"b": key // 16})
        return _format_path(pat, {v[0]: key})

    def bad(kind, key):
        return good(kind, key).replace(".js", "") if kind == "l" else good(kind, key)

    probs = []
    if explorer_path_problems(rec, good)[0]:
        probs.append(f"control: the record's own formatter is reported: {explorer_path_problems(rec, good)[0][:2]}")
    if not explorer_path_problems(rec, bad)[0]:
        probs.append("control: a data_path that drops '.js' of kind l is not reported")
    return probs


def c_preflight_peak(out=None):
    probs = []
    # the peak formula on a two-stage toy plan whose second stage shrinks its outputs
    plan_ = {"tensor": ({"tensor/a.npy": 100}, {"tmp:tensor/x": 50}, 0, 0),
             "tables": ({"tables/b.parquet": 30}, {"tmp:tables/y": 200}, 100, 0)}
    with tempfile.TemporaryDirectory() as d:
        ns = argparse.Namespace(out=d, reference_cache=None, xref_parts=None, redo=False, reindex=False)

        def need(stage, dims, opts):
            disk, tmp, _c, _u = plan_[stage]
            return common.Need(stage=stage, mem_holds={"x": 0.01}, disk_bytes=disk, tmp_bytes=tmp, notes=[])

        def cleanup(out_, stage, opts):
            return {"remove": [], "unmatched": [], "current": plan_[stage][2], "unmatched_bytes": plan_[stage][3]}
        with patched(common, mem_need=need, stage_cleanup=cleanup):
            rec = common.disk_need(["tensor", "tables"], common.REAL_DIMS, ns)
            if (rec["peak_bytes"], rec["peak_stage"]) != (230, "tables"):
                probs.append(f"peak {rec['peak_bytes']} at {rec['peak_stage']}, expected 230 at tables "
                             "(max(100 + 50, 100 + 30 - 100 + 200))")
            plan_["tables"] = ({"tables/b.parquet": 30}, {"tmp:tables/y": 50}, 100, 0)
            rec = common.disk_need(["tensor", "tables"], common.REAL_DIMS, ns)
            if (rec["peak_bytes"], rec["peak_stage"]) != (150, "tensor"):
                probs.append(f"peak {rec['peak_bytes']} at {rec['peak_stage']}, expected 150 at tensor")
    # removed files recorded in info.removed_unmatched (a converted toy stage)
    from tahoemap import cli
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "embed"))
        with open(os.path.join(d, "embed", "old_file.bin"), "wb") as fh:
            fh.write(b"x" * 123)
        toy = types.ModuleType("toy_embed")
        toy.VERSION = 1
        toy.run_stage = lambda out_, opts: {"n": 1}
        ns = cli.make_parser().parse_args(["embed", "--out", d, "--data", d])
        ns.data_in = d
        conv = common.is_converted
        # the toy stage's input check is not what this check tests: with effects converted, missing_inputs names
        # atlas/effects/keys/genes.parquet (absent in the empty OUT) and _run_converted would stop (request core--6)
        with patched(common, stage_module=lambda s: toy if s == "embed" else importlib.import_module(
                f"tahoemap.{common.STAGE_MODULES[s]}"), is_converted=lambda m: m == "embed" or (m != "embed" and
                                                                                                 conv(m))), \
                patched(cli, missing_inputs=lambda a_, stage_: []):
            try:
                cli._run_converted("embed", ns, time.time())
            except SystemExit as e:
                probs.append(f"the toy converted stage stopped: {e}")
        if not os.path.isfile(os.path.join(d, "stages", "embed.json")):
            return verdict(probs + ["the toy converted stage wrote no stamp"],
                           counted="; 2 toy plans, 1 toy converted stage")
        with open(os.path.join(d, "stages", "embed.json"), encoding="utf-8") as fh:
            stamp = json.load(fh)
        got = (stamp.get("info") or {}).get("removed_unmatched")
        if got != [{"path": "embed/old_file.bin", "bytes": 123}]:
            probs.append(f"info.removed_unmatched = {got!r}")
        if os.path.exists(os.path.join(d, "embed", "old_file.bin")):
            probs.append("the unmatched file was not removed")
        if stamp.get("version") != 1 or "options" not in stamp:
            probs.append(f"toy stamp {stamp}")
    return verdict(probs, counted="; 2 toy plans, 1 toy converted stage")


# ============================================================================= the check lists, the runner entry, main
def _bh_plain(p):
    """Benjamini-Hochberg on p values, the textbook loop (reference for bh_memory)."""
    idx = [i for i in range(len(p)) if p[i] == p[i]]
    m = len(idx)
    srt = sorted(idx, key=lambda i: (p[i], i))
    q = [float("nan")] * len(p)
    best = 1.0
    for r in range(m, 0, -1):
        i = srt[r - 1]
        best = min(best, p[i] * m / r)
        q[i] = best
    return q


def c_bh_memory():
    """bh_log10 equals a plain BH, and its traced peak stays within common.bh_bytes (R7: need() counts it)."""
    import tracemalloc
    probs = []
    rng = np.random.default_rng(5)
    p = rng.random(1000)
    p[::9] = np.nan
    p[5] = 0.0
    with np.errstate(divide="ignore"):
        got = common.q_from_log10(common.bh_log10(np.log10(p)), np.float64)
    want = np.array(_bh_plain(list(p)))
    if not np.allclose(got, want, rtol=1e-12, atol=0, equal_nan=True):
        probs.append(f"bh_log10 differs from a plain BH (max diff {np.nanmax(np.abs(got - want)):.3g})")
    ratios = []
    for n, dt in ((2_000_000, np.float64), (2_000_000, np.float32), (300_000, np.float64)):
        x = np.log10(rng.random(n)).astype(dt)
        x[::13] = np.nan
        tracemalloc.start()
        try:
            common.bh_log10(x)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        need = common.bh_bytes(n, dt)
        ratios.append(f"{n:,} {np.dtype(dt).name}: {peak / n:.1f} B/test, {peak / need:.2f} of bh_bytes")
        if peak > need:
            probs.append(f"bh_log10 on {n:,} {np.dtype(dt).name} tests held {peak:,} bytes > bh_bytes {need:,}")
    return verdict(probs, counted="; " + "; ".join(ratios))


def c_runner_items():
    """80-harness 8.2 step 5: run(ctx)'s items are what tests/run_tests.py recognises. With tests/_helpers.py:
    instances of the Result class of the module the runner imports (tests/ on sys.path, name `_helpers`), test
    "test_contract", block "test_contract::<check>", status and detail kept (a Result of another module object of
    the same file, such as the round-1 `from tests import _helpers`, is not one: negative control). Without it:
    (check, value) tuples. child_rows returns the rows of a child process."""
    rows = [("a", "PASS", "x (0.2 s)"), ("b:out", "LEGACY", "y"), ("c", "SKIP", "z"), ("d", "FAIL", "w")]
    probs = []
    tup = runner_items(rows, helpers=types.SimpleNamespace())
    want = [("a", (True, "x (0.2 s)")), ("b:out", ("skip", "LEGACY: y")), ("c", ("skip", "z")), ("d", (False, "w"))]
    if tup != want:
        probs.append(f"tuples without _helpers: {tup}")
    got = child_rows(only=["in_use_text"])
    if [r[:2] for r in got] != [("in_use_text", "PASS")]:
        probs.append(f"child_rows(only=in_use_text): {[r[:2] for r in got]} {got[0][2][:300] if got else ''}")
    hp = os.path.join(HERE, "_helpers.py")
    if not os.path.exists(hp):
        return verdict(probs, counted=f"; {len(tup)} tuples; child rows {len(got)}; tests/_helpers.py is not there "
                                      "(it comes with the harness): Result items not checked")
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    hm = importlib.import_module("_helpers")
    items = runner_items(rows)
    for (name, st, det), it in zip(rows, items):
        if not isinstance(it, hm.Result):
            probs.append(f"{name}: {type(it).__module__}.{type(it).__name__} is not the runner's _helpers.Result")
        elif (it.test, it.block, it.status, it.detail) != ("test_contract", f"test_contract::{name}", st, det):
            probs.append(f"{name}: test {it.test!r}, block {it.block!r}, status {it.status!r}")
    spec = importlib.util.spec_from_file_location("tc_helpers_second_copy", hp)
    other = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(other)
    if any(isinstance(it, hm.Result) for it in runner_items(rows, helpers=other)):
        probs.append("negative control: a Result of a second module object of tests/_helpers.py passed isinstance")
    return verdict(probs, counted=f"; {len(items)} Result items, {len(tup)} tuples, child rows {len(got)}")


RETIRE_FILE = os.path.join(HERE, "retire", "contract.txt")
RETIRE_CONTROL = "test_windows::files\ttest_contract::in_use_text\tharness\tCORE-11"


def retire_problems(lines, rounds, checks):
    """Problems of retire entries (80-harness 8.5): four tab-separated fields; a test_contract replacement names a
    check of this file; `until` is `-` or a package of a later round than the contract (an entry is ignored once its
    `until` has landed, so a package that can land before the contract would let the old block run again at the
    contract's land). rounds {} (no plan/spec/packages.json): `until` not checked."""
    probs = []
    for i, line in enumerate(lines, 1):
        line = line.rstrip("\r\n")
        if not line.strip() or line.startswith("#"):
            continue
        f = line.split("\t")
        if len(f) != 4 or not all(x.strip() for x in f):
            probs.append(f"line {i}: {len(f)} fields")
            continue
        _block, repl, until, _reason = f
        stem, _, chk = repl.partition("::")
        if repl != "-" and stem == "test_contract" and chk not in checks:
            probs.append(f"line {i}: replacement {repl} is not a check of test_contract")
        if until != "-" and rounds:
            r = rounds.get(until)
            if r is None:
                probs.append(f"line {i}: until {until!r} is not a package")
            elif r <= rounds.get("contract", 1):
                probs.append(f"line {i}: until {until} (round {r}) can land before the contract (round "
                             f"{rounds.get('contract', 1)}); the entry would be ignored at the contract's land")
    return probs


def c_retire_entries():
    """tests/retire/contract.txt by retire_problems, with the rounds of plan/spec/packages.json; negative control:
    the round-1 entry `test_windows::files ... harness` (harness is round 1 and lands first)."""
    checks = {n for n, _ in STATIC_CHECKS + OUTPUT_CHECKS}
    data = read_json_file(os.path.join(REPO, "plan", "spec", "packages.json"))
    rounds = {d.get("name"): d.get("round") for d in data if isinstance(d, dict)} if isinstance(data, list) else {}
    with open(RETIRE_FILE, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    probs = retire_problems(lines, rounds, checks)
    n = sum(1 for x in lines if x.strip() and not x.startswith("#"))
    if rounds and len(retire_problems([RETIRE_CONTROL], rounds, checks)) != 1:
        probs.append("negative control: the round-1 `until harness` entry was not found")
    return verdict(probs, counted=f"; {n} entries" + ("" if rounds else "; plan/spec/packages.json absent: `until` "
                                                                        "not checked"))


STATIC_CHECKS = (
    ("stage_order", c_stage_order), ("signatures", c_signatures), ("flags_registry", c_flags_registry),
    ("flags_doc", c_flags_doc), ("schema", c_schema), ("ft_scan", c_ft_scan), ("numeric_tree", c_numeric_tree),
    ("xref_uses", c_xref_uses), ("imports_resolve", c_imports_resolve), ("seeds", c_seeds),
    ("one_definition", c_one_definition), ("deleted", c_deleted), ("vehicle", c_vehicle),
    ("write_json", c_write_json), ("keys", c_keys), ("cli", c_cli), ("line_length", c_line_length),
    ("no_model_names", c_no_model_names), ("deprecated_unused", c_deprecated_unused),
    ("legacy_inventory", c_legacy_inventory), ("identifiers", c_identifiers_schema),
    ("flags_random_blocks", c_flags_random_blocks), ("in_use_text", c_in_use_text),
    ("numeric_clean:code", c_numeric_clean), ("preflight_peak", c_preflight_peak), ("bh_memory", c_bh_memory),
    ("lists_off_on:code", c_lists_code), ("runner_items", c_runner_items), ("retire_entries", c_retire_entries),
    ("parquet_batches", c_parquet_batches), ("numeric_clean:xref_marks", c_numeric_clean_xref_marks),
)
OUTPUT_CHECKS = (
    ("schema_complete", c_schema_complete), ("twins", c_twins), ("keys:output", c_keys_output),
    ("flags_in_outputs", c_flags_in_outputs), ("numeric_clean", c_numeric_clean),
    ("identifiers:output", c_identifiers_out), ("legacy_units", c_legacy_units), ("stamps", c_stamps),
    ("xref_writes", c_xref_writes), ("numeric_beside_xref", c_numeric_beside_xref),
    ("lookups_write_nothing", c_lookups_write_nothing), ("lists_off_on", c_lists_off),
    ("lists_off_on:with_suite_lists", c_lists_on), ("explorer_paths", c_explorer_paths),
)
# names the brief and earlier files use for some checks (8.5, section 11)
ALIASES = {"schema_files": "schema", "banned_words": "numeric_clean", "preflight": "preflight_peak",
           "check_numeric_tree": "numeric_tree"}


def schema_complete(out):
    """The schema_complete check on a finished run: (status, detail). Other tests may call it."""
    return c_schema_complete(out)


def run_checks(out=None, only=None, stream=sys.stdout, static=True):
    res = Results(integration=integration(), stream=stream)
    only = {ALIASES.get(x, x) for x in only} if only else None
    if static:
        for name, fn in STATIC_CHECKS:
            if only is None or name in only or name.split(":")[0] in only:
                res.run(name, fn)
    if out:
        for name, fn in OUTPUT_CHECKS:
            if only is None or name in only or name.split(":")[0] in only:
                res.run(name, fn, out)
    return res


def _ctx_get(ctx, key):
    if isinstance(ctx, dict):
        return ctx.get(key)
    return getattr(ctx, key, None)


RUN_CHILD_TIMEOUT = 4 * RERUN_TIMEOUT + 1800
SECONDS_RE = re.compile(r"\((\d+(?:\.\d+)?) s\)$")


def runner_items(rows, helpers=None):
    """The runner's items (80-harness 8.2 step 5) of [(check, status, detail)]: instances of the Result class of the
    `_helpers` module the runner imported (sys.modules["_helpers"]: the same module object, so that the runner's
    isinstance holds), with test "test_contract" and block "test_contract::<check>" (LEGACY needs a Result); without
    that module (name, value) tuples, LEGACY as a skip naming it."""
    hm = sys.modules.get("_helpers") if helpers is None else helpers
    R = getattr(hm, "Result", None)
    items = []
    for name, status, detail in rows:
        if R is not None:
            m = SECONDS_RE.search(detail)
            try:
                items.append(R(test="test_contract", block=f"test_contract::{name}", status=status, detail=detail,
                               seconds=float(m.group(1)) if m else 0.0, required=TEST["required"],
                               package=TEST["package"], platform="any"))
                continue
            except TypeError:
                R = None
        if status == "PASS":
            items.append((name, (True, detail)))
        elif status == "SKIP":
            items.append((name, ("skip", detail)))
        elif status == "LEGACY":
            items.append((name, ("skip", "LEGACY: " + detail)))
        else:
            items.append((name, (False, detail)))
    return items


def child_rows(out=None, workdir=None, only=None, integration_mode=None):
    """[(check, status, detail)] of run_checks in a child process (`--json`): the checks read whole tables, and in
    the runner's process that memory would stay and count in the peak RSS of every later child it measures (wait4
    ru_maxrss carries the parent's resident pages over fork). The child's output goes to <workdir>/contract/
    test_contract.log; a child that leaves no rows is one FAIL row `run` with the end of its log."""
    base = os.path.join(workdir, "contract") if workdir else None
    if base:
        os.makedirs(base, exist_ok=True)
    env = dict(os.environ)
    if base and not env.get("TAHOEMAP_TEST_WORKDIR"):
        env["TAHOEMAP_TEST_WORKDIR"] = base
    if integration_mode:
        env["TAHOEMAP_INTEGRATION"] = "1"
    with tempfile.TemporaryDirectory(dir=base, prefix="tc_child_") as tmp:
        js = os.path.join(tmp, "rows.json")
        log = os.path.join(base or tmp, "test_contract.log")
        cmd = [sys.executable, os.path.abspath(__file__), "--json", js] + (["--out", out] if out else ["--static"])
        if only:
            cmd += ["--only", ",".join(only)]
        try:
            with open(log, "w", encoding="utf-8", newline="\n") as fh:
                code = subprocess.run(cmd, cwd=REPO, env=env, stdout=fh, stderr=subprocess.STDOUT,
                                      timeout=RUN_CHILD_TIMEOUT).returncode
        except subprocess.TimeoutExpired:
            code = f"timeout after {RUN_CHILD_TIMEOUT} s"
        got = read_json_file(js)
        if isinstance(got, dict) and isinstance(got.get("rows"), list):
            return [(str(n), str(st), str(d)) for n, st, d in got["rows"]]
        try:
            with open(log, encoding="utf-8", errors="replace") as fh:
                tail = fh.read()[-1500:]
        except OSError:
            tail = ""
        return [("run", "FAIL", f"the child process left no rows (exit {code}; log {log}): {tail}")]


def run(ctx):
    """The test runner's entry (8.6): the static checks and the checks of the fixture run in ctx.out, run in a child
    process (child_rows), returned as the runner's items (runner_items)."""
    rows = child_rows(_ctx_get(ctx, "out") or None, _ctx_get(ctx, "workdir"),
                      integration_mode=bool(_ctx_get(ctx, "integration")) or integration())
    return runner_items(rows)


def fresh_run(workdir, seed=0):
    """Synthetic data (tests/make_synthetic_tahoe.py), the offline reference fixtures and a full pipeline run with
    --memory-gb min(memory_gb_default(), TAHOEMAP_TEST_MEMORY_GB). Returns OUT."""
    os.makedirs(workdir, exist_ok=True)
    data = os.path.join(workdir, f"data_seed{seed}")
    out = os.path.join(workdir, f"out_seed{seed}")
    cache = os.path.join(workdir, f"reference_cache_seed{seed}")
    if not os.path.exists(os.path.join(data, "ground_truth.json")):
        shutil.rmtree(data, ignore_errors=True)
        subprocess.run([sys.executable, os.path.join(HERE, "make_synthetic_tahoe.py"), data, "--seed", str(seed)],
                       check=True, cwd=REPO)
    shutil.rmtree(cache, ignore_errors=True)
    fx = os.path.join(HERE, "fixtures", "reference_cache")
    if os.path.isdir(fx):
        shutil.copytree(fx, cache)
    shutil.rmtree(out, ignore_errors=True)
    mem = min(common.memory_gb_default(), float(os.environ.get("TAHOEMAP_TEST_MEMORY_GB", "6") or 6))
    cmd = [sys.executable, "-m", "tahoemap", "run", "--data", data, "--out", out, "--min-cells", "10", "--offline",
           "--dims", "32", "--memory-gb", f"{mem:g}", "--reference-cache", cache]
    if os.path.exists(os.path.join(data, "ground_truth.json")):
        cmd += ["--truth", os.path.join(data, "ground_truth.json")]
    t0 = time.time()
    with open(os.path.join(workdir, f"pipeline_seed{seed}.log"), "w", encoding="utf-8") as log:
        r = subprocess.run(cmd, cwd=REPO, stdout=log, stderr=subprocess.STDOUT)
    print(f"pipeline: exit {r.returncode} in {(time.time() - t0) / 60:.1f} min ({' '.join(cmd[3:])})", flush=True)
    if r.returncode != 0:
        raise SystemExit(f"the fixture pipeline failed: see {workdir}/pipeline_seed{seed}.log")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--static", action="store_true", help="only the checks that need no run")
    ap.add_argument("--out", default=None, help="a finished run to check")
    ap.add_argument("--workdir", default=None, help="where the fresh fixture run goes (default: a temporary folder)")
    ap.add_argument("--only", default=None, help="comma-separated check names")
    ap.add_argument("--json", default=None, help="write {\"rows\": [[check, status, detail], ...]} here (run(ctx))")
    a = ap.parse_args(argv)
    only = [x.strip() for x in a.only.split(",") if x.strip()] if a.only else None
    out = a.out
    tmp = None
    if not a.static and not out:
        if a.workdir:
            wd = a.workdir
        else:
            wd = tmp = tempfile.mkdtemp(prefix="tahoemap_contract_")
        out = fresh_run(wd)
    print(f"test_contract (contract {common.CONTRACT}): static checks" + (f" and the run in {out}" if out else ""),
          flush=True)
    try:
        res = run_checks(out=None if a.static else out, only=only)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    if a.json:
        common.write_json({"rows": [list(r) for r in res.rows]}, a.json)
    c = res.counts()
    print(f"\ntest_contract: {len(res.rows)} checks: {counts_text(c)}", flush=True)
    return 1 if c["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
