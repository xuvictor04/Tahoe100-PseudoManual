"""flags - the flag registry and the flag layer (contract 2.0.0, sections 3.2 and 4).

A flag is computed from finished numbers, from the design, from an option value or from a cross-reference, and is
written only into flag-role units (masks, records, id lists, rendered text, tallies). No number, row, order, cut or file
depends on a flag. Every flag id is a registry entry (tahoemap/data/flags_registry.json plus one part per package in
tahoemap/data/flags/); its text is the entry's template filled with numbers by render(). Test modes (read at each
call): TAHOEMAP_FLAGS_TEST=blank | random:<seed>, TAHOEMAP_FLAG_THRESHOLDS=extreme."""

import hashlib
import json
import os
import re
import string
from dataclasses import dataclass
from typing import Mapping

import numpy as np

CONTRACT = "2.0.0"

REGISTRY_FILE = "tahoemap/data/flags_registry.json"
PARTS_DIR = "tahoemap/data/flags"
FLAGS_TEST_ENV = "TAHOEMAP_FLAGS_TEST"
THRESHOLDS_ENV = "TAHOEMAP_FLAG_THRESHOLDS"
RANDOM_BLOCK = 2 ** 24
ENTRY_KEYS = ("id", "level", "stage", "source", "function", "rule", "definition", "inputs", "thresholds", "fields",
              "template")
THRESHOLD_KEYS = ("value", "option", "unit", "definition")
FIELD_KEYS = ("dtype", "definition")
FIELD_DTYPES = ("bool", "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64", "float16",
                "float32", "float64", "list<int32>", "list<int64>", "list<float32>")
SOURCE_RE = re.compile(r"^(numeric|design|option|xref:[a-z][a-z0-9_]*|suite_list:[a-z][a-z0-9_]*)$")
ID_RE = re.compile(r"^[a-z][a-z0-9_]{2,63}$")
FUNCTION_RE = re.compile(r"^tahoemap(\.[A-Za-z_][A-Za-z0-9_]*)+$")
TEMPLATE_MAX = 300
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class RegistryError(ValueError):
    """An invalid or duplicate registry entry (the message names the part)."""


@dataclass(frozen=True)
class FlagEntry:
    id: str
    level: tuple
    stage: str
    source: str
    function: str
    rule: str
    definition: str
    inputs: tuple
    thresholds: dict
    fields: dict
    template: str
    part: str


# ----------------------------------------------------------------------------- the registry (4.1, 4.2)
def _path(rel):
    return os.path.join(_ROOT, *rel.split("/"))


def _part_files():
    d = _path(PARTS_DIR)
    if not os.path.isdir(d):
        return []
    return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith(".json")]


def registry_key() -> tuple:
    """(path, mtime, size) of the header and every part: the cache key of registry()."""
    key = []
    for p in [_path(REGISTRY_FILE)] + _part_files():
        try:
            st = os.stat(p)
            key.append((p, st.st_mtime_ns, st.st_size))
        except OSError:
            key.append((p, None, None))
    return tuple(key)


_CACHE = {}


def header() -> dict:
    """The registry header (format, sources, storage_dense_max)."""
    with open(_path(REGISTRY_FILE), encoding="utf-8") as fh:
        return json.load(fh)


def _template_fields(template):
    names = []
    for _, fname, _, _ in string.Formatter().parse(template):
        if fname is not None and fname != "":
            names.append(re.split(r"[.\[]", fname)[0])
    return names


def check_entry(e: dict, part: str, axes=None, stages=None) -> list[str]:
    """Problems of one raw registry entry (4.2); [] when valid."""
    from . import common
    where = f"{part}: {e.get('id', '?')}"
    probs = []
    keys = set(e) if isinstance(e, dict) else set()
    if not isinstance(e, dict):
        return [f"{part}: an entry is not an object"]
    if keys - set(ENTRY_KEYS):
        probs.append(f"{where}: unknown keys {sorted(keys - set(ENTRY_KEYS))}")
    if set(ENTRY_KEYS) - keys:
        probs.append(f"{where}: missing keys {sorted(set(ENTRY_KEYS) - keys)}")
        return probs
    if not isinstance(e["id"], str) or not ID_RE.match(e["id"]):
        probs.append(f"{where}: id must match {ID_RE.pattern}")
    if not isinstance(e["level"], list) or not e["level"] or not all(isinstance(x, str) for x in e["level"]):
        probs.append(f"{where}: level must be a non-empty list of axis names")
    elif axes is not None:
        for a in e["level"]:
            if a not in axes:
                probs.append(f"{where}: level axis {a!r} is not in schema.AXES")
    stages = common.STAGES if stages is None else stages
    if e["stage"] not in stages:
        probs.append(f"{where}: stage {e['stage']!r} is not a stage")
    if not isinstance(e["source"], str) or not SOURCE_RE.match(e["source"]):
        probs.append(f"{where}: source {e['source']!r} (numeric, design, option, xref:<part>, xref:reference, "
                     "suite_list:<list>)")
    if not isinstance(e["function"], str) or not FUNCTION_RE.match(e["function"]):
        probs.append(f"{where}: function must be 'tahoemap.<module>.<qualname>'")
    for k in ("rule", "definition", "template"):
        if not isinstance(e[k], str) or not e[k].strip():
            probs.append(f"{where}: {k} must be a non-empty string")
    if not isinstance(e["inputs"], list) or not all(isinstance(x, str) and ":" in x for x in e["inputs"]):
        probs.append(f"{where}: inputs must be a list of '<OUT-relative file>:<column or array>'")
    th = e["thresholds"]
    if not isinstance(th, dict):
        probs.append(f"{where}: thresholds must be an object")
        th = {}
    for nm, t in th.items():
        if not isinstance(t, dict) or set(t) != set(THRESHOLD_KEYS):
            probs.append(f"{where}: threshold {nm} needs exactly the keys {THRESHOLD_KEYS}")
            continue
        if isinstance(t["value"], bool) or not isinstance(t["value"], (int, float)):
            probs.append(f"{where}: threshold {nm}: value must be a number")
        if t["option"] is not None and not isinstance(t["option"], str):
            probs.append(f"{where}: threshold {nm}: option must be an option dest or null")
        if not isinstance(t["definition"], str) or not t["definition"].strip():
            probs.append(f"{where}: threshold {nm}: empty definition")
        if not re.match(r"^[a-z][a-z0-9_]*$", nm):
            probs.append(f"{where}: threshold name {nm!r}")
    fl = e["fields"]
    if not isinstance(fl, dict):
        probs.append(f"{where}: fields must be an object")
        fl = {}
    for nm, f in fl.items():
        if not isinstance(f, dict) or set(f) != set(FIELD_KEYS):
            probs.append(f"{where}: field {nm} needs exactly the keys {FIELD_KEYS}")
            continue
        if f["dtype"] not in FIELD_DTYPES:
            probs.append(f"{where}: field {nm}: dtype {f['dtype']!r} (numeric or key dtypes only)")
        if not isinstance(f["definition"], str) or not f["definition"].strip():
            probs.append(f"{where}: field {nm}: empty definition")
        if nm in th:
            probs.append(f"{where}: {nm} is both a field and a threshold")
    if isinstance(e["template"], str):
        if len(e["template"]) > TEMPLATE_MAX:
            probs.append(f"{where}: template longer than {TEMPLATE_MAX} characters")
        try:
            used = _template_fields(e["template"])
        except ValueError as x:
            probs.append(f"{where}: template does not parse: {x}")
            used = []
        for u in used:
            if u not in fl and u not in th:
                probs.append(f"{where}: template field {u!r} is neither a field nor a threshold")
    texts = [("id", e["id"]), ("rule", e["rule"]), ("definition", e["definition"]), ("template", e["template"])]
    texts += [(f"threshold {k} definition", (v or {}).get("definition", "")) for k, v in th.items()
              if isinstance(v, dict)]
    texts += [(f"field {k} definition", (v or {}).get("definition", "")) for k, v in fl.items() if isinstance(v, dict)]
    for what, txt in texts:
        txt = str(txt).replace("_", " ") if what == "id" else str(txt)
        for w, _ in common.banned_hits(txt):
            probs.append(f"{where}: {what} holds the word or sign {w!r} (A5)")
    return probs


def _load_raw():
    """[(part name, raw entry)], the header and the problems found."""
    hdr = header()
    probs = []
    if hdr.get("format") != 1:
        probs.append(f"{REGISTRY_FILE}: format {hdr.get('format')!r}, expected 1")
    if hdr.get("flags"):
        probs.append(f"{REGISTRY_FILE}: the contract header defines no flag of its own")
    raw = []
    for p in _part_files():
        try:
            with open(p, encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError) as e:
            probs.append(f"{os.path.basename(p)}: cannot be read: {e}")
            continue
        part = doc.get("part") if isinstance(doc, dict) else None
        stem = os.path.splitext(os.path.basename(p))[0]
        if not isinstance(part, str) or part.replace("-", "_") != stem:
            probs.append(f"{os.path.basename(p)}: 'part' must name the package of this file ({stem})")
            part = stem
        if set(doc) - {"part", "flags"}:
            probs.append(f"{os.path.basename(p)}: unknown keys {sorted(set(doc) - {'part', 'flags'})}")
        for e in doc.get("flags") or []:
            raw.append((part, e))
    return hdr, raw, probs


def problems() -> list[str]:
    """Every problem of the merged registry (4.1, 4.2): entry format, levels, words, duplicate ids across parts."""
    from . import schema
    hdr, raw, probs = _load_raw()
    axes = schema._merged_parts().axes
    seen = {}
    for part, e in raw:
        probs += check_entry(e, part, axes=axes)
        fid = e.get("id") if isinstance(e, dict) else None
        if fid in seen:
            probs.append(f"duplicate flag id {fid!r}: parts {seen[fid]} and {part}")
        seen[fid] = part
    _ = hdr
    return probs


def registry() -> dict:
    """{id: FlagEntry} of the header and every part, merged; cached; RegistryError on any invalid entry."""
    key = registry_key()
    if key in _CACHE:
        return _CACHE[key]
    probs = problems()
    if probs:
        raise RegistryError("; ".join(probs[:20]) + (f" (and {len(probs) - 20} more)" if len(probs) > 20 else ""))
    _, raw, _ = _load_raw()
    reg = {}
    for part, e in raw:
        reg[e["id"]] = FlagEntry(id=e["id"], level=tuple(e["level"]), stage=e["stage"], source=e["source"],
                                 function=e["function"], rule=e["rule"], definition=e["definition"],
                                 inputs=tuple(e["inputs"]), thresholds=dict(e["thresholds"]),
                                 fields=dict(e["fields"]), template=e["template"], part=part)
    _CACHE.clear()
    _CACHE[key] = dict(sorted(reg.items()))
    return _CACHE[key]


def entry(flag_id: str) -> FlagEntry:
    reg = registry()
    if flag_id not in reg:
        raise KeyError(f"flag id {flag_id!r} is not in the registry")
    return reg[flag_id]


def ids(stage: str | None = None, level: tuple | None = None, source: str | None = None) -> list[str]:
    """Sorted ids of the entries with this stage, level and source (each None: any)."""
    return sorted(i for i, e in registry().items() if (stage is None or e.stage == stage)
                  and (level is None or tuple(e.level) == tuple(level)) and (source is None or e.source == source))


def __getattr__(name):
    if name == "FLAG_FUNCTIONS":
        return frozenset(e.function for e in registry().values())
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def storage_dense_max() -> int:
    return int(header().get("storage_dense_max", 268435456))


# ----------------------------------------------------------------------------- modes and thresholds (4.5, 4.6)
_OPTIONS = {}


def configure(opts) -> None:
    """cli calls it before each stage: the option values that thresholds name (None keeps the registry value)."""
    _OPTIONS.clear()
    for e in registry().values():
        for t in e.thresholds.values():
            dest = t.get("option")
            if dest:
                _OPTIONS[dest] = getattr(opts, dest, None)


def mode() -> str:
    """'normal' | 'blank' | 'random:<seed>' from TAHOEMAP_FLAGS_TEST (read at each call)."""
    v = os.environ.get(FLAGS_TEST_ENV, "").strip()
    if not v:
        return "normal"
    if v == "blank":
        return "blank"
    m = re.fullmatch(r"random:(-?[0-9]+)", v)
    if m:
        return f"random:{int(m.group(1))}"
    raise ValueError(f"{FLAGS_TEST_ENV}={v!r}: 'blank' or 'random:<seed>' (or unset)")


def thresholds_mode() -> str:
    """'normal' | 'extreme' from TAHOEMAP_FLAG_THRESHOLDS (read at each call)."""
    v = os.environ.get(THRESHOLDS_ENV, "").strip()
    if not v:
        return "normal"
    if v == "extreme":
        return "extreme"
    raise ValueError(f"{THRESHOLDS_ENV}={v!r}: 'extreme' (or unset)")


def _threshold_pairs():
    return sorted((i, n) for i, e in registry().items() for n in e.thresholds)


def threshold(flag_id: str, name: str) -> float:
    """The threshold in effect: -1000 x (k + 1) in mode extreme (k = position of (id, name) among every pair of the
    registry, sorted); else the option value when the threshold names an option configured with a value; else the
    registry value."""
    e = entry(flag_id)
    if name not in e.thresholds:
        raise KeyError(f"flag {flag_id} has no threshold {name!r}")
    if thresholds_mode() == "extreme":
        k = _threshold_pairs().index((flag_id, name))
        return -1000.0 * (k + 1)
    t = e.thresholds[name]
    dest = t.get("option")
    if dest and _OPTIONS.get(dest) is not None:
        return float(_OPTIONS[dest])
    return float(t["value"])


def thresholds_in_effect(stage: str) -> dict:
    """{flag_id: {name: value}} for the stage's flags with thresholds."""
    return {i: {n: threshold(i, n) for n in sorted(e.thresholds)} for i, e in registry().items()
            if e.stage == stage and e.thresholds}


def _seeded_rng(text):
    s = int.from_bytes(hashlib.blake2b(text.encode(), digest_size=8).digest(), "little")
    return np.random.default_rng(s)


def _random_dense(flag_id, level, shape, seed):
    rng = _seeded_rng(f"{seed}|{flag_id}|{','.join(level)}|{tuple(int(x) for x in shape)}")
    out = np.empty(tuple(int(x) for x in shape), dtype=bool)
    flat = out.reshape(-1)
    n = flat.size
    for i in range(0, n, RANDOM_BLOCK):
        j = min(n, i + RANDOM_BLOCK)
        flat[i:j] = rng.random(j - i, dtype=np.float32) < 0.5
    return out


def _evaluated_len(evaluated):
    ev = tuple(np.asarray(a) for a in evaluated)
    if not ev:
        raise ValueError("evaluated: an index tuple with one int array per axis")
    n = len(ev[0])
    if any(len(a) != n for a in ev):
        raise ValueError("evaluated: index arrays of different lengths")
    return ev, n


def _as_vector(computed, evaluated):
    """computed as a bool vector over `evaluated` (an index tuple of set positions is turned into that vector)."""
    ev, n = _evaluated_len(evaluated)
    if isinstance(computed, tuple):
        sets = tuple(np.asarray(a, dtype=np.int64) for a in computed)
        if len(sets) != len(ev):
            raise ValueError("computed index tuple and evaluated differ in axes")
        ev_keys = np.rec.fromarrays([a.astype(np.int64) for a in ev])
        set_keys = np.rec.fromarrays(sets)
        return np.isin(ev_keys, set_keys)
    v = np.asarray(computed, dtype=bool).reshape(-1)
    if v.size != n:
        raise ValueError(f"computed: {v.size} values over {n} evaluated positions")
    return v


def mask(flag_id: str, computed, evaluated=None) -> np.ndarray:
    """The final mask under the test mode (4.6): normal = computed; blank = all False; random:<seed> = a draw seeded
    by the seed, the id, the level and the shape (dense: blocks of 2**24 positions, float32 draws < 0.5; sparse: one
    draw per evaluated position, positions not evaluated never set). bool, same shape as computed (sparse: a vector
    over evaluated)."""
    e = entry(flag_id)
    m = mode()
    if evaluated is None:
        comp = np.asarray(computed, dtype=bool)
        if m == "normal":
            return comp.copy()
        if m == "blank":
            return np.zeros(comp.shape, dtype=bool)
        return _random_dense(flag_id, e.level, comp.shape, int(m.split(":", 1)[1]))
    vec = _as_vector(computed, evaluated)
    if m == "normal":
        return vec.copy()
    if m == "blank":
        return np.zeros(vec.shape, dtype=bool)
    rng = _seeded_rng(f"{int(m.split(':', 1)[1])}|{flag_id}|{','.join(e.level)}|{vec.size}")
    return rng.random(vec.size, dtype=np.float32) < 0.5


# ----------------------------------------------------------------------------- storage (4.4)
def flag_folder(flag_id: str) -> str:
    """OUT-relative folder of a flag's files: <STAGE_DIRS[stage]>/flags, or xref/<part>/flags for stage xref (the
    XrefPart whose module defines the entry's function)."""
    from . import common, xref_registry
    e = entry(flag_id)
    if e.stage == common.XREF_STAGE:
        mod = e.function.rsplit(".", 1)[0]
        for p in xref_registry.parts().values():
            if mod == p.module or e.function.startswith(p.module + "."):
                return f"{common.STAGE_DIRS[common.XREF_STAGE]}/{p.name}/flags"
        raise RegistryError(f"flag {flag_id}: stage xref, but no XrefPart has the module of {e.function}")
    return f"{common.STAGE_DIRS[e.stage]}/flags"


def key_columns(level) -> list[str]:
    """The key column of each axis of a level (4.4): the entity's key column; a second axis of one entity is named by
    its axis; an axis without entity by its axis name."""
    from . import schema
    sch = schema._merged_parts()
    cols, seen = [], set()
    for a in level:
        ax = sch.axes.get(a)
        ent = sch.entities.get(ax.entity) if ax is not None and ax.entity else None
        if ent is not None and ax.entity not in seen:
            cols.append(ent.key_column)
            seen.add(ax.entity)
        else:
            cols.append(a)
    return cols


def is_dense(flag_id: str, out: str | None = None) -> bool:
    """True when the product of the level's axis sizes is at most storage_dense_max (sizes on `out`, else REAL_DIMS
    for axes given by Dims fields; an axis without a size counts as dense)."""
    from . import common, schema
    e = entry(flag_id)
    sch = schema._merged_parts()
    n = 1
    for a in e.level:
        ax = sch.axes[a]
        size = None
        if out is not None:
            try:
                size = schema.axis_size(out, a)
            except (KeyError, OSError, ValueError, TypeError):
                size = None
        if size is None:
            s = str(ax.size or "")
            if s and not s.startswith(("rows:", "json:")):
                size = schema.dims_expr(s, common.REAL_DIMS)
        if size is None:
            return True
        n *= int(size)
    return n <= storage_dense_max()


def file_specs() -> list:
    """The FileSpecs of every flag's files, generated from the registry (masks: role flag; record key columns: key;
    field columns: flag_record). Packages write no FileSpec for them."""
    from . import schema
    specs = []
    sch = schema._merged_parts()
    for fid, e in registry().items():
        try:
            folder = flag_folder(fid)
        except RegistryError:
            continue
        pkg = e.part
        keyc = key_columns(e.level)
        ents = []
        for a in e.level:
            ax = sch.axes.get(a)
            ents.append(ax.entity if ax is not None else "")
        specs.append(schema.FileSpec(
            path=f"{folder}/{fid}.npy", stage=e.stage, package=pkg, kind="npy", required=False,
            definition=f"flag {fid}: mask over {', '.join(e.level)} (true where the rule {e.rule} holds)",
            columns=(schema.Col("mask", "bool", "flag", f"flag {fid}: {e.rule}"),), axes=tuple(e.level)))
        cols = [schema.Col(c, "int32", "key", f"index of axis {a} of a set position", entity=en)
                for c, a, en in zip(keyc, e.level, ents)]
        cols += [schema.Col(n, f["dtype"], "flag_record", f["definition"]) for n, f in e.fields.items()]
        specs.append(schema.FileSpec(
            path=f"{folder}/{fid}_record.parquet", stage=e.stage, package=pkg, kind="parquet", required=False,
            definition=f"flag {fid}: one row per set position with its numbers", columns=tuple(cols),
            keys=tuple(keyc)))
    return specs


def _abs(out, rel):
    return os.path.join(out, *rel.split("/"))


def _axis_lengths(out, level, shape=None):
    from . import schema
    sizes = []
    for i, a in enumerate(level):
        s = schema.axis_size(out, a)
        if s is None and shape is not None:
            s = int(shape[i])
        sizes.append(s)
    return sizes


def write(out: str, flag_id: str, computed, fields: dict | None = None, evaluated=None) -> np.ndarray:
    """Applies mask() and writes the flag's files (4.4). Dense level: computed = bool array of the level's shape;
    writes <id>.npy and, when the entry has fields, <id>_record.parquet (one row per set position, sorted by key).
    Sparse level (product above storage_dense_max): evaluated = index tuple of the evaluated positions sorted by key,
    computed = bool vector over it (or an index tuple of the set positions); only the record is written. Returns the
    final mask (dense array or vector over evaluated)."""
    import pandas as pd
    from . import common
    e = entry(flag_id)
    fields = dict(fields or {})
    unknown = set(fields) - set(e.fields)
    if unknown or (e.fields and set(e.fields) - set(fields)):
        raise ValueError(f"flag {flag_id}: fields {sorted(fields)} differ from the registry's {sorted(e.fields)}")
    folder = flag_folder(flag_id)
    keyc = key_columns(e.level)
    if evaluated is None:
        comp = np.asarray(computed, dtype=bool)
        want = _axis_lengths(out, e.level, comp.shape)
        if list(comp.shape) != [int(x) for x in want]:
            raise ValueError(f"flag {flag_id}: computed shape {comp.shape}, level {e.level} has sizes {want}")
        final = mask(flag_id, comp)
        common.write_array(final, out, f"{folder}/{flag_id}.npy")
        if not e.fields:
            return final
        idx = np.nonzero(final)
        rec = {c: idx[i].astype(np.int32) for i, c in enumerate(keyc)}
        for n, f in e.fields.items():
            v = np.asarray(fields[n])
            rec[n] = v[idx].astype(f["dtype"]) if v.shape == final.shape else v.astype(f["dtype"])
        common.write_table(pd.DataFrame(rec), out, f"{folder}/{flag_id}_record.parquet")
        return final
    ev, n = _evaluated_len(evaluated)
    final = mask(flag_id, computed, evaluated=ev)
    rec = {c: ev[i][final].astype(np.int32) for i, c in enumerate(keyc)}
    for nm, f in e.fields.items():
        v = np.asarray(fields[nm])
        if v.shape[0] != n:
            raise ValueError(f"flag {flag_id}: field {nm} has {v.shape[0]} values over {n} evaluated positions")
        rec[nm] = v[final].astype(f["dtype"])
    common.write_table(pd.DataFrame(rec), out, f"{folder}/{flag_id}_record.parquet")
    return final


def read_mask(out: str, flag_id: str) -> np.ndarray:
    """The dense mask of a flag (dense storage only)."""
    p = _abs(out, f"{flag_folder(flag_id)}/{flag_id}.npy")
    if not os.path.exists(p):
        raise FileNotFoundError(f"{flag_id}: no dense mask ({p}); a sparse flag is read with read_set")
    return np.load(p)


def read_set(out: str, flag_id: str, columns=None):
    """The key columns (and fields) of the set positions: the record when written, else from the dense mask."""
    import pandas as pd
    folder = flag_folder(flag_id)
    rp = _abs(out, f"{folder}/{flag_id}_record.parquet")
    keyc = key_columns(entry(flag_id).level)
    if os.path.exists(rp):
        df = pd.read_parquet(rp)
    else:
        m = read_mask(out, flag_id)
        idx = np.nonzero(m)
        df = pd.DataFrame({c: idx[i].astype(np.int32) for i, c in enumerate(keyc)})
    if columns is not None:
        df = df[list(dict.fromkeys(list(keyc) + list(columns)))]
    return df


def ids_column(masks: dict) -> np.ndarray:
    """Per row the ids whose mask is set, sorted, joined by ';' ('' when none)."""
    items = sorted(masks.items())
    if not items:
        return np.array([], dtype=object)
    n = len(np.asarray(items[0][1]))
    res = np.full(n, "", dtype=object)
    for fid, m in items:
        m = np.asarray(m, dtype=bool)
        if m.shape != (n,):
            raise ValueError(f"ids_column: mask {fid} has shape {m.shape}, not ({n},)")
        sel = np.flatnonzero(m)
        res[sel] = [f"{x};{fid}" if x else fid for x in res[sel]]
    return res


# ----------------------------------------------------------------------------- text (4.3, 4.8)
def render(flag_id: str, values: Mapping) -> str:
    """The entry's template filled from `values` (record fields) and the thresholds in effect. KeyError for a missing
    field; TypeError for a str value (a template never glues a label to a word)."""
    e = entry(flag_id)
    vals = {}
    for k, v in dict(values).items():
        if isinstance(v, (str, bytes)):
            raise TypeError(f"render {flag_id}: value of {k} is text; a flag text holds numbers only")
        if isinstance(v, np.generic):
            v = v.item()
        vals[k] = v
    for nm in e.thresholds:
        vals.setdefault(nm, threshold(flag_id, nm))
    for u in _template_fields(e.template):
        if u not in vals:
            raise KeyError(f"render {flag_id}: field {u!r} missing")
    return e.template.format(**vals)


def _md(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def doc_markdown(part: str) -> str:
    """The text of docs/flags/<part>.md: every flag of that package's registry part, generated from the registry."""
    reg = [e for e in registry().values() if e.part == part]
    L = [f"# Flags of package {part}", "",
         f"Generated by `flags.doc_markdown(\"{part}\")` from `{PARTS_DIR}/{part.replace('-', '_')}.json`; do not "
         "edit (test_contract.flags_doc compares). Format and rules: docs/flags.md.", ""]
    if not reg:
        L += ["This package defines no flag.", ""]
    for e in sorted(reg, key=lambda x: x.id):
        L += [f"## `{e.id}`", "",
              "| field | value |", "|---|---|",
              f"| level | {', '.join(e.level)} |", f"| stage | {e.stage} |", f"| source | {e.source} |",
              f"| function | `{e.function}` |", f"| rule | `{_md(e.rule)}` |", f"| definition | {_md(e.definition)} |",
              f"| inputs | {', '.join(f'`{x}`' for x in e.inputs) or '-'} |",
              f"| template | `{_md(e.template)}` |", ""]
        if e.thresholds:
            L += ["| threshold | value | option | unit | definition |", "|---|---|---|---|---|"]
            for n, t in sorted(e.thresholds.items()):
                opt = f"`--{t['option'].replace('_', '-')}`" if t["option"] else "-"
                L.append(f"| `{n}` | {t['value']} | {opt} | {_md(t['unit'])} | {_md(t['definition'])} |")
            L.append("")
        if e.fields:
            L += ["| record field | dtype | definition |", "|---|---|---|"]
            for n, f in e.fields.items():
                L.append(f"| `{n}` | {f['dtype']} | {_md(f['definition'])} |")
            L.append("")
    return "\n".join(L).rstrip("\n") + "\n"


def registry_record(out: str | None = None) -> dict:
    """The registry as data for surfaces (ids, level, stage, source, rule, definition, inputs, template, thresholds
    in effect)."""
    res = {}
    for i, e in registry().items():
        res[i] = {"level": list(e.level), "stage": e.stage, "source": e.source, "rule": e.rule,
                  "definition": e.definition, "inputs": list(e.inputs), "template": e.template,
                  "thresholds": {n: threshold(i, n) for n in sorted(e.thresholds)},
                  "fields": {n: f["definition"] for n, f in e.fields.items()}}
    return res
