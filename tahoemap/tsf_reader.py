"""tsf_reader - read the explorer's data files (TSF1 shards) with Python and numpy only.

Every TSF1 file of the explorer (OUT/explorer/web/d/*.js and the files of the data volumes OUT/explorer/data_<k>/,
data_dd_<k>/) is one ASCII line:

    TAHOE_SHARD("<id>","<base64 of zlib.compress(container)>");

The container (docs/explorer-data.md has the full format):

    bytes 0..3     b"TSF1"
    bytes 4..7     H, the header length (uint32, little-endian)
    bytes 8..8+H   the header: UTF-8 JSON, padded with spaces to a multiple of 8 bytes
    from B0 = 8 + H rounded up to 8: the blobs (offsets are relative to B0)

The header lists the arrays ({"t": type, "shape": [...], "off": offset, "n": bytes, "sh": 1 when stored
byte-planar}) and the tables ({"n": rows, "cols": [...]}). A column is numeric like an array, or "str" (the values in
the header, null = missing), "dict" (a list of distinct values "d" and an array of codes "c") or "json" (one JSON
value per row in the header: list cells). Numbers are little-endian; NaN marks a missing float; "na" gives the value
that marks a missing integer and "pd" the pandas dtype the column was written from (restore() gives it back). The
header's "meta" holds the file's keys and parts, or the whole of a JSON source; "part" ({k, of}) marks one part of a
file split by rows above file_max_mb (<path>.part<k>.js).

The explorer folder (OUT/explorer) holds the volumes: web (pages and d/ meta files) and data_<k> / data_dd_<k> (the
data files cut in path order). d/paths.js holds the path scheme (EXPLORER_PATHS) and d/volumes.js the first and last
path of each volume.

Use:
    python tsf_reader.py FILE.js ...                 prints what each file holds (parts with their column roles)
    python tsf_reader.py --root OUT/explorer KIND KEY [PART]   the file of a key (kind and key as in d/paths.js);
                                                     a PART is printed whole as JSON ([--max-chars N] cuts it with
                                                     '... (N of M characters)')
    from tsf_reader import read_shard               header, arrays, tables = read_shard("g/00/0000.js")
    from tsf_reader import read_path, read_part     read_part("OUT/explorer", "x", 123, "lfc")

arrays: {name: numpy array with its exact stored bytes}; tables: {name: {column: numpy array or list}}.
"""

import base64
import bisect
import json
import os
import re
import struct
import sys
import zlib

import numpy as np

CONTRACT = "2.0.0"
MAGIC = b"TSF1"
TYPES = {"f32": "<f4", "f16": "<f2", "f64": "<f8", "i8": "i1", "u8": "u1", "i16": "<i2", "u16": "<u2",
         "i32": "<i4", "u32": "<u4", "i64": "<i8", "u64": "<u8"}
LINE = re.compile(r'^TAHOE_SHARD\("([^"]+)","([A-Za-z0-9+/=]*)"\);\s*$')
CALL = re.compile(r"^\s*([A-Za-z_$][\w$.]*)\s*\((.*)\)\s*;?\s*$", re.S)


def unwrap(text):
    """(id, container bytes) of a shard file's text."""
    m = LINE.match(text.strip("\ufeff"))
    if not m:
        raise ValueError("not a TAHOE_SHARD line")
    return m.group(1), zlib.decompress(base64.b64decode(m.group(2)))


def blob(body, b0, spec, shape=None):
    """The numpy array a header entry describes (exact bytes; a copy owning its memory)."""
    dt = np.dtype(TYPES[spec["t"]])
    raw = body[b0 + spec["off"]: b0 + spec["off"] + spec["n"]]
    if spec.get("sh") and dt.itemsize > 1:
        raw = np.frombuffer(raw, np.uint8).reshape(dt.itemsize, -1).T.tobytes()
    a = np.frombuffer(raw, dt).copy()
    return a.reshape(shape if shape is not None else spec.get("shape", [a.size]))


def decode(body):
    """(header, arrays, tables) of a container (the bytes inside the zlib stream)."""
    if body[:4] != MAGIC:
        raise ValueError("not a TSF1 container")
    hl = struct.unpack("<I", body[4:8])[0]
    head = json.loads(body[8:8 + hl].decode("utf-8"))
    b0 = 8 + ((hl + 7) // 8) * 8
    arrays = {k: blob(body, b0, v) for k, v in head.get("arrays", {}).items()}
    tables = {}
    for name, t in head.get("tables", {}).items():
        cols = {}
        for c in t["cols"]:
            if c["t"] in ("str", "json"):
                cols[c["name"]] = list(c["v"])
            elif c["t"] == "dict":
                codes = blob(body, b0, c["c"], [t["n"]])
                d = c["d"]
                cols[c["name"]] = [d[int(i)] for i in codes]
            else:
                cols[c["name"]] = blob(body, b0, c, [t["n"]])
        tables[name] = cols
    return head, arrays, tables


def read_shard(path):
    """(header, arrays, tables) of a shard file."""
    with open(path, encoding="ascii") as fh:
        sid, body = unwrap(fh.read())
    head, arrays, tables = decode(body)
    if head.get("id") != sid:
        raise ValueError(f"{path}: the line names shard {sid}, its header {head.get('id')}")
    return head, arrays, tables


def restore(spec, values):
    """A decoded table column as the values it was written from: a pandas Series with the dtype of 'pd' (missing
    integers and booleans from the 'na' mark). Needs pandas."""
    import pandas as pd
    pdn = spec.get("pd", "")
    if spec["t"] in ("str", "dict", "json"):
        s = pd.Series(values, dtype=object)
        if pdn.startswith("string"):
            return s.astype(pdn)
        return s
    v = values
    if "na" in spec:
        m = v == spec["na"]
        if pdn == "boolean":
            return pd.Series(pd.arrays.BooleanArray(np.where(m, 0, v).astype(bool), m))
        if pdn == "object:bool":
            return pd.Series([None if mm else bool(x) for x, mm in zip(v, m)], dtype=object)
        if pdn[:1] in ("I", "U"):
            return pd.Series(pd.arrays.IntegerArray(np.where(m, 0, v).astype(np.int64), m)).astype(pdn)
        return pd.Series(v)
    if pdn == "bool":
        return pd.Series(v.astype(bool))
    if pdn in ("int64", "uint64", "int32", "int16", "int8", "uint8", "uint16", "uint32", "float32", "float64",
               "float16"):
        return pd.Series(v.astype(pdn))
    if pdn[:1] in ("I", "U") and spec["t"] == "f64":
        return pd.Series(pd.array([None if x != x else int(x) for x in v], dtype=pdn))
    return pd.Series(v)


def read_frames(path):
    """(header, arrays, tables) of a shard file with every table as a pandas DataFrame of the written dtypes."""
    import pandas as pd
    head, arrays, raw = read_shard(path)
    tables = {}
    for name, cols in raw.items():
        specs = {c["name"]: c for c in head["tables"][name]["cols"]}
        tables[name] = pd.DataFrame({k: restore(specs[k], v) for k, v in cols.items()},
                                    index=pd.RangeIndex(head["tables"][name]["n"]))
    return head, arrays, tables


# ----------------------------------------------------------------------------- paths and volumes
def js_object(path):
    """The JSON argument of a JavaScript call file (d/paths.js, d/volumes.js, d/hosts.js)."""
    with open(path, encoding="utf-8") as fh:
        m = CALL.match(fh.read())
    if m is None:
        raise ValueError(f"{path}: not one function call")
    return json.loads(m.group(2))


def paths_record(root):
    """EXPLORER_PATHS as the web volume's d/paths.js holds it (root: OUT/explorer)."""
    obj = js_object(os.path.join(root, "web", "d", "paths.js"))
    return obj.get("paths", obj)


def format_path(rec, kind, key):
    """The volume-relative path of a key: the pattern of the kind formatted with the key (and the bucket b = col //
    bucket, k = col // 4096 where the pattern names them)."""
    pattern, keydef, _vol = rec["kinds"][kind]
    names = sorted(set(re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)", pattern)))
    if not names:
        return pattern
    values = {n: key for n in names}
    m = re.match(r"\s*([A-Za-z_]\w*)\s*=\s*(.+)$", str(keydef))
    if m and isinstance(key, int):
        rhs = m.group(2)
        src = re.findall(r"[A-Za-z_]\w*", rhs)
        values[m.group(1)] = eval(rhs, {"__builtins__": {}}, {src[0]: key})  # noqa: S307 - the declared record
    return eval("f" + repr(pattern), {"__builtins__": {}}, values)  # noqa: S307 - the declared record


def volume_of(root, rel, family="data"):
    """The volume holding a volume-relative path: binary search on the first paths of d/volumes.js."""
    vols = [v for v in js_object(os.path.join(root, "web", "d", "volumes.js"))
            if v["name"].startswith(family + "_") and (family != "data" or not v["name"].startswith("data_dd_"))]
    vols.sort(key=lambda v: v["first"])
    firsts = [v["first"] for v in vols]
    i = bisect.bisect_right(firsts, rel) - 1
    if i < 0 or rel > vols[i]["last"]:
        raise KeyError(f"{rel}: in no {family} volume of d/volumes.js")
    return vols[i]["name"]


def read_path(root, kind, key):
    """(header, arrays, tables) of the file of a key (root: OUT/explorer; kind and key as in d/paths.js); a file
    split into parts is read whole (tables concatenated, arrays joined along their first axis)."""
    rec = paths_record(root)
    rel = format_path(rec, kind, key)
    fam = rec["kinds"][kind][2]

    def where(r):           # the file of a volume-relative path (each part of a split file in its own volume)
        try:
            vol = "web" if fam == "web" else volume_of(root, r, fam)
        except KeyError:
            return None
        return os.path.join(root, vol, *r.split("/"))
    p = where(rel)
    if p is not None and os.path.exists(p):
        return read_shard(p)
    parts = []
    k = 1
    while True:
        q = where(rel[:-3] + f".part{k}.js")
        if q is None or not os.path.exists(q):
            break
        parts.append(read_shard(q))
        k += 1
    if not parts:
        raise FileNotFoundError(os.path.join(root, rel))
    head = dict(parts[0][0])
    head.pop("part", None)
    arrays = {n: np.concatenate([x[1][n] for x in parts], axis=0) for n in parts[0][1]}
    tables = {}
    for n in parts[0][2]:
        tables[n] = {c: (np.concatenate([x[2][n][c] for x in parts]) if isinstance(parts[0][2][n][c], np.ndarray)
                         else sum((list(x[2][n][c]) for x in parts), [])) for c in parts[0][2][n]}
    return head, arrays, tables


def read_part(root, kind, key, part):
    """One part of the file of a key: an array, a table ({column: values}) or, for 'meta', the header's meta."""
    head, arrays, tables = read_path(root, kind, key)
    if part == "meta":
        return head.get("meta") or {}
    if part in arrays:
        return arrays[part]
    if part in tables:
        return tables[part]
    raise KeyError(f"{kind} {key}: no part {part!r} (arrays {sorted(arrays)}, tables {sorted(tables)})")


def _roles(kind):
    """{part: {column: role}} of a file kind from the package's INNER_SPECS (empty outside the package)."""
    try:
        from tahoemap import schema
        sets = schema.load().inner_specs
    except Exception:  # noqa: BLE001 - outside the package: no roles
        return {}
    res = {}
    for name, lst in sets.items():
        if name == f"explorer_{kind}" or name.startswith(f"explorer_{kind}:"):
            for s in lst:
                res[s.path.rsplit(".", 1)[0]] = {c.name: c.role for c in s.columns}
    return res


META_CHARS = 100          # characters of a meta value describe() prints before '... (k of N characters)'


def _cut(text, n):
    """text, or its first n characters followed by '... (n of N characters)' (R3); n None or 0: the whole text."""
    if not n or len(text) <= n:
        return text
    return f"{text[:n]}... ({n:,} of {len(text):,} characters; --max-chars 0 prints all)"


def describe(p, head, arrays, tables, max_chars=META_CHARS):
    roles = _roles(head.get("kind", ""))
    print(f"{p}: shard {head['id']} ({head.get('kind')}), run {head.get('run')}"
          + (f", part {head['part']['k']} of {head['part']['of']}" if head.get("part") else ""))
    for k, a in arrays.items():
        r = roles.get(k, {})
        role = next(iter(r.values()), "") if r else ""
        print(f"  array {k}: {a.dtype} {list(a.shape)}" + (f" ({role})" if role else ""))
    for k, t in tables.items():
        r = roles.get(k, {})
        cols = ", ".join(f"{c} ({r[c]})" if c in r else c for c in t)
        print(f"  table {k}: {head['tables'][k]['n']} rows; columns {cols}")
    for k, v in sorted((head.get("meta") or {}).items()):
        print(f"  meta {k}: {_cut(json.dumps(v), max_chars)}")


def _plain(v):
    """v with every numpy array as a list of every value (numpy's own text form of a long array leaves values
    out)."""
    if isinstance(v, np.ndarray):
        return v.tolist()
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if isinstance(v, np.generic):
        return v.item()
    return v


def _part_json(v):
    """A part as JSON text: a table as {column: [every value]}, an array as nested lists, meta as it is."""
    return json.dumps(_plain(v), default=str)


def main(argv):
    """python -m tahoemap.tsf_reader [--max-chars N] FILE.js ... | --root EXPLORER KIND KEY [PART]: describe files
    (meta values cut at --max-chars, default 100, with '... (k of N characters)'), or print one part whole as JSON
    (cut only when --max-chars N is given)."""
    argv = list(argv)
    max_chars = None
    if "--max-chars" in argv:
        i = argv.index("--max-chars")
        max_chars = int(argv[i + 1])
        del argv[i:i + 2]
    if argv[:1] == ["--root"]:
        root, kind, key = argv[1], argv[2], argv[3]
        key = int(key) if re.fullmatch(r"-?[0-9]+", key) else key
        head, arrays, tables = read_path(root, kind, key)
        if len(argv) > 4:
            print(_cut(_part_json(read_part(root, kind, key, argv[4])), max_chars))
            return 0
        describe(f"{kind} {key}", head, arrays, tables, META_CHARS if max_chars is None else max_chars)
        return 0
    for p in argv:
        head, arrays, tables = read_shard(p)
        describe(p, head, arrays, tables, META_CHARS if max_chars is None else max_chars)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
