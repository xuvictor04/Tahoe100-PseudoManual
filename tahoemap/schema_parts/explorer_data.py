"""Schema part of package explorer-data (contract 6.1; 70-surfaces 6.2, 6.3, 12.1): the explorer path scheme
(EXPLORER_PATHS), the files of stage explorer by pattern, the inner spec sets of its TSF1 shards, the stage's
constants as parameters, its options and the cross-reference files it reads. Its existence marks the package landed.

Every data file of the explorer is a TSF1 shard (tahoemap/tsf_reader.py). A shard holds parts: each part is the rows
or the slice of one source file (a FileSpec of a converted stage) for the keys of the shard. The routing of every
source FileSpec to an explorer file kind and part (ROUTES, built by routes()) is computed from the merged schema: the
entity of a table's partition or key column, or of an array's axes, decides the kind; the part's columns are the
stored columns of the source FileSpec, with role, dtype and definition copied (70-surfaces 6.3), so a decoded part is
compared unit by unit like its source. A source whose size at REAL_DIMS is above data_volume_max_mb is not split into
parts: d/files.js lists it with its bytes and that reason (R19).

The FileSpecs and inner spec sets that depend on the other parts are built once per merge of the schema (FILESPECS
and INNER_SPECS are lazy sequences: the build reads the other parts through schema._merged_parts with this part's
dynamic records left out, then adds them)."""
import collections.abc
import dataclasses
import re

from tahoemap.schema import Axis, Col, FileSpec, Option, Param
from tahoemap.xref_registry import XrefUse

PACKAGE = "explorer-data"
ROOT = "explorer"

# The path scheme of every explorer file (LOOKUPS-EXPLORER-214, CORE-136): kind -> (pattern, key, volume family).
# Keys are keys.py indices (label-free ranks). links.data_path formats a pattern; d/paths.js holds this record.
EXPLORER_PATHS = {
    "format": "TSF1", "bucket": 16, "data_volume_max_mb": 4500, "web_max_mb": 905,
    "file_max_mb": 95, "file_warn_mb": 50, "max_entries": 1000, "max_path": 80,
    "kinds": {
        "g": ("g/{b // 100:02d}/{b:04d}.js", "b = col // 16", "data"),
        "x": ("x/{col // 1000:02d}/{col:05d}.js", "col", "data"),
        "p": ("p/{dd // 100:02d}/{dd:04d}.js", "dd", "data"),
        "y": ("y/{dd // 100:02d}/{dd:04d}.js", "dd", "data_dd"),
        "l": ("l/{line:02d}.js", "line", "data"),
        "m": ("m/{module // 100:02d}/{module:04d}.js", "module", "data"),
        "dr": ("dr/{drug_rank:03d}.js", "drug_rank", "data"),
        "pl": ("pl/{plate:02d}.js", "plate", "data"),
        "cs": ("cs/{cset // 100:03d}.js", "cset // 100", "data"),
        "t": ("t/{name}.js", "source file name", "data"),
        "xg": ("xr/g/{b // 100:02d}/{b:04d}.js", "b = col // 16", "data"),
        "xd": ("xr/dr/{drug_rank:03d}.js", "drug_rank", "data"),
        "xl": ("xr/l.js", "-", "data"),
        "xm": ("xr/m.js", "-", "data"),
        "xs": ("xr/suite/{name}.js", "suite list name", "data"),
        "xu": ("xr/u/{geno_unit // 100:02d}.js", "geno_unit // 100", "data"),
        "xv": ("xr/v/{name}.js", "validation table name", "data"),
        "meta": ("d/{name}.js", "name", "web"),
        "search": ("d/search/{k:02d}.js", "k = col // 4096", "web")}}

SEARCH_BLOCK = 4096                   # tokens per search shard (the "search" kind: k = col // 4096)
CS_BLOCK = 100                        # sets per cs/ file
XU_BLOCK = 100                        # genotype units per xr/u/ file
DDL_STORED = "float16"                # x part dtype of the per-line tensor slices (70-surfaces 6.3)

# The stages whose files the explorer shows (contract 2.3 STAGE_READS of explorer, without the surfaces vault and
# map, which the explorer links to or copies) and the side each belongs to.
NUMERIC_SOURCES = ("build", "effects", "tensor", "tables", "embed", "relations", "graph", "comparisons")
XREF_SOURCES = ("reference", "xref", "validate")
SOURCE_STAGES = NUMERIC_SOURCES + XREF_SOURCES
TEXT_KINDS = ("md", "txt", "html", "js", "css", "canvas", "bin")

# entity -> file kind (numeric side, cross-reference side); "" = the whole file in one t/ or xr/v/ file
ENTITY_KIND = {
    "gene": ("g", "xg"), "dd": ("p", "xd"), "drug": ("dr", "xd"), "line": ("l", "xl"), "module": ("m", "xm"),
    "plate": ("pl", ""), "well": ("pl", ""), "vp": ("pl", ""), "profile": ("pl", ""), "cset": ("cs", ""),
    "geno_unit": ("", "xu")}
# the kinds whose files hold several keys (a block axis replaces the key axis of an array slice)
BLOCK_KINDS = ("g", "xg", "cs", "xu", "pl", "xd", "xl", "xm")

# explicit routes of 70-surfaces 6.3 (source path -> (kind, part name, stored dtype)); every other source is routed
# by the generic rule of routes()
EXPLICIT = {
    "tensor/DDL_lfc.npy": ("x", "lfc", DDL_STORED), "tensor/DDL_lfc_W0.npy": ("x", "lfc_W0", DDL_STORED),
    "tensor/DDL_lfc_raw.npy": ("x", "lfc_raw", DDL_STORED), "tensor/DDL_z.npy": ("x", "z", DDL_STORED),
    "tensor/DDL_z_unscaled.npy": ("x", "z_unscaled", DDL_STORED)}
# the y kind (--line-dd): per drug-dose slices of the per-line tensor (70-surfaces 6.3), each corrected array with
# its uncorrected twins (D1, R9): lfc with lfc_W0 and lfc_raw, z with z_unscaled
LINE_DD = {"tensor/DDL_lfc.npy": "lfc", "tensor/DDL_lfc_W0.npy": "lfc_W0", "tensor/DDL_lfc_raw.npy": "lfc_raw",
           "tensor/DDL_z.npy": "z", "tensor/DDL_z_unscaled.npy": "z_unscaled"}
# the arrays export --explorer --with-effects publishes whole as release files below 2 GiB (cut along axis 1): the
# per-line tensor with every twin (D1) and the well tensors, which no explorer part holds (R19: size above
# data_volume_max_mb)
RELEASE_TENSORS = ("tensor/DDL_lfc.npy", "tensor/DDL_lfc_W0.npy", "tensor/DDL_lfc_raw.npy", "tensor/DDL_z.npy",
                   "tensor/DDL_z_unscaled.npy", "tensor/R.npy", "tensor/R_W0.npy")
# rows per file at REAL_DIMS of an axis that has no Dims size (a file pattern with one file per plate group)
PER_FILE_AXIS = {"build_row": ("NP / P", lambda d: -(-int(d.NP) // max(1, int(d.P))))}
# part names of 70-surfaces 6.3 for single sources (the generic name is the source path with '.' for '/')
ALIASES = {
    "tables/gene_dd.parquet": "gdd", "tables/line_effects.parquet": "le", "tables/drug_line_top.parquet": "dlt",
    "relations/gene_relations.parquet": "rel", "graph/edges.parquet": "gedge", "tables/genes.parquet": "gene",
    "embed/genes.parquet": "egene", "graph/nodes.parquet": "node", "tables/drug_line_response.parquet": "dlr",
    "embed/drug_similarity.parquet": "sim", "tables/dd_pairs.parquet": "ddpairs", "tables/drugs.parquet": "drug",
    "embed/drugs.parquet": "edrug", "tables/lines.parquet": "line", "tables/plates.parquet": "plate",
    "tables/wells.parquet": "wells", "tables/well_pairs.parquet": "wpairs", "graph/modules.parquet": "module",
    "atlas/effects/W1.npy": "w1", "atlas/effects/W1_raw.npy": "w1_raw", "atlas/effects/W2.npy": "w2",
    "atlas/effects/position_effect.npy": "position_effect", "atlas/effects/Z.npy": "z_well",
    "atlas/effects/Z_unscaled.npy": "z_well_unscaled",
    "atlas/effects/position_n_donors_used.npy": "position_n_donors_used", "tensor/well_counts.npy": "counts",
    "atlas/effects/plate_base.npy": "plate_base", "atlas/effects/plate_offset.npy": "plate_offset",
    "tensor/line_center.npy": "line_center", "tensor/line_scale.npy": "line_scale",
    "tensor/line_scale_source.npy": "line_scale_source", "atlas/effects/DD_lfc.npy": "lfc",
    "atlas/effects/DD_lfc_W0.npy": "lfc_W0", "atlas/effects/DD_z.npy": "z",
    "atlas/effects/DD_z_unscaled.npy": "z_unscaled",
    "atlas/effects/DD_poseff.npy": "poseff", "atlas/effects/DD_call.npy": "call",
    "atlas/effects/DD_call_unscaled.npy": "call_unscaled"}
# second routes of pair tables: the rows again under the other key (a projection of the first part, LOOKUPS-EXPLORER
# PROJECTIONS): (source path, key column, part name)
PROJECTIONS = (("relations/gene_relations.parquet", "col_b", "relb"), ("graph/edges.parquet", "col_b", "gedgeb"),
               ("tables/drug_line_response.parquet", "line", "dlr"), ("tables/dd_pairs.parquet", "dd_b", "ddpairsb"))

BLOCK_AXIS = "explorer_block"
AXES = [Axis(BLOCK_AXIS, "", "", "the keys of one explorer file in key order (the 16 tokens of a gene bucket, the "
             "sets of a cs file, the units of an xr/u file, the wells or plate-doses of a plate, the drug-doses of "
             "a drug); the file's meta key 'keys' lists them")]


# ----------------------------------------------------------------------------- routing (70-surfaces 6.3)
@dataclasses.dataclass(frozen=True)
class Route:
    src: str                 # source FileSpec path (may hold '*': every matching file is its own part)
    stage: str               # source stage
    kind: str                # explorer file kind (EXPLORER_PATHS)
    part: str                # part name inside the shard (unique per kind)
    form: str                # "rows" (table rows of each key), "slice" (array slices), "whole", "listed"
    entity: str = ""         # entity of the key column or the sliced axis
    key: str = ""            # rows: the key column; slice: ""
    axis: int = -1           # slice: the axis sliced
    dtype: str = ""          # stored dtype when it differs from the source (DDL in x: float16)
    projection: bool = False # rows stored a second time under another key
    reason: str = ""         # listed: why the file is in d/files.js only

    @property
    def side(self) -> str:
        return "xref" if self.stage in XREF_SOURCES else "numeric"


def part_name(path: str) -> str:
    """The generic part name of a source file: its OUT path without extension, '/' replaced by '.'."""
    stem = re.sub(r"\.(parquet|npy|npz|json|csv|tsv|gmt)$", "", path)
    return stem.replace("/", ".")


def _dims_value(expr, dims):
    if dims is None or not expr:
        return None
    try:
        v = 1
        for p in str(expr).split("*"):
            p = p.strip()
            v *= int(p) if p.isdigit() else int(getattr(dims, p))
        return v
    except (AttributeError, ValueError):
        return None


ITEMSIZE = {"bool": 1, "int8": 1, "uint8": 1, "int16": 2, "uint16": 2, "float16": 2, "int32": 4, "uint32": 4,
            "float32": 4, "int64": 8, "uint64": 8, "float64": 8}


def real_bytes(spec, axes, dims, shape=None) -> int | None:
    """Bytes of an array FileSpec at `dims` (REAL_DIMS): axis sizes given by Dims expressions at dims, other axes at
    the size of `shape` (the run's file) or None when unknown."""
    n = 1
    for i, a in enumerate(spec.axes):
        ax = axes.get(a)
        v = _dims_value(getattr(ax, "size", ""), dims) if ax is not None else None
        if v is None and shape is not None and i < len(shape):
            v = int(shape[i])
        if v is None:
            return None
        n *= v
    dt = spec.columns[0].dtype if spec.columns else "float32"
    return n * ITEMSIZE.get(dt, 4)


def file_real_bytes(spec, axes, dims, shape=None) -> int | None:
    """Bytes of ONE file of an array FileSpec at `dims` (a pattern FileSpec: one file of it, e.g. one plate group of
    the build: build_row = NP / P rows); None when unknown."""
    n = 1
    for i, a in enumerate(spec.axes):
        ax = axes.get(a)
        v = _dims_value(getattr(ax, "size", ""), dims) if ax is not None else None
        if v is None and a in PER_FILE_AXIS and dims is not None:
            v = PER_FILE_AXIS[a][1](dims)
        if v is None and shape is not None and i < len(shape):
            v = int(shape[i])
        if v is None:
            return None
        n *= v
    dt = spec.columns[0].dtype if spec.columns else "float32"
    return n * ITEMSIZE.get(dt, 4)


def streamed_whole(route) -> bool:
    """A whole array of a file pattern (one file per plate group of the build): written in its own folder of t/
    (t/<folder>/<file>.js, split by rows into <file>.part<k>.js above file_max_mb without encoding it whole)."""
    return route.form == "whole" and route.src.endswith(".npy") and ("*" in route.src or "{" in route.src)


def whole_name(route, name) -> str:
    """The {name} of a whole file's path: the part name; for streamed_whole routes the last '.' becomes '/' (a folder
    per file pattern, so the file and its parts have one FileSpec pattern that no other t/ pattern overlaps)."""
    if streamed_whole(route):
        i = name.rfind(".")
        return name[:i] + "/" + name[i + 1:]
    return name


def listed_reason(rel, bytes_real) -> str:
    """The reason d/files.js gives for a source no part shows (R19): its size and where it is published."""
    where = ("published whole by export --explorer --with-effects as release files below 2 GiB (cut along axis 1; "
             "RELEASE_ASSETS.txt)" if rel in RELEASE_TENSORS else "in OUT only")
    return (f"size above data_volume_max_mb ({EXPLORER_PATHS['data_volume_max_mb']} MiB): "
            f"{(bytes_real or 0) / 2 ** 30:.1f} GiB at REAL_DIMS; no explorer option includes it; {where}")


def _key_entity(spec, axes_entities):
    """(key column, entity) deciding a table's rows: the partition column, else the first key column with an entity
    of ENTITY_KIND; ("", "") when none."""
    cols = {c.name: c for c in spec.columns}
    order = ([spec.partition] if spec.partition else []) + list(spec.keys)
    for k in order:
        c = cols.get(k)
        if c is not None and c.entity in ENTITY_KIND and c.role in ("key", "key_ref"):
            return k, c.entity
    return "", ""


def is_legacy(col) -> bool:
    return str(col.definition).lstrip().startswith("legacy:")


def without_legacy(obj, spec):
    """A JSON source object without the keys its FileSpec declares as legacy units (the parts hold no legacy unit;
    7.2): each legacy Col name (dotted path, '*' = one segment) removed where it matches."""
    pats = [c.name.split(".") for c in spec.columns if is_legacy(c)]
    if not pats or not isinstance(obj, dict):
        return obj

    def drop(o, pat):
        if not isinstance(o, dict) or not pat:
            return
        head, rest = pat[0], pat[1:]
        keys = list(o) if head in ("*", "**") else [head]
        for k in keys:
            if k not in o:
                continue
            if not rest or head == "**":
                del o[k]
            else:
                drop(o[k], rest)
    out = json_copy(obj)
    for pat in pats:
        drop(out, pat)
    return out


def json_copy(o):
    if isinstance(o, dict):
        return {k: json_copy(v) for k, v in o.items()}
    if isinstance(o, list):
        return [json_copy(v) for v in o]
    return o


def routes(specs, axes, dims=None) -> list:
    """The route of every source FileSpec (converted stages of SOURCE_STAGES; text kinds and files whose every unit
    is a run fact or legacy are left out: they hold no data unit). axes: {name: Axis}."""
    res = []
    for s in specs:
        if s.stage not in SOURCE_STAGES or s.kind in TEXT_KINDS:
            continue
        units = [c for c in s.columns if c.role not in ("run_fact", "text") and not is_legacy(c)]
        if not units or str(s.definition).lstrip().startswith("legacy:"):
            continue
        side = 1 if s.stage in XREF_SOURCES else 0
        whole = "xv" if side else "t"
        if s.when == "with_suite_lists":
            whole = "xs"
        name = part_name(s.path)
        if s.path in EXPLICIT:
            kind, part, dt = EXPLICIT[s.path]
            res.append(Route(s.path, s.stage, kind, part, "slice", "gene", axis=0, dtype=dt))
            continue
        if "*" in s.path or "{" in s.path:
            if s.kind == "npy":     # one file per pattern match: shown whole unless one file is above the limit
                big = file_real_bytes(s, axes, dims)
                if big is None or big > EXPLORER_PATHS["data_volume_max_mb"] * 2 ** 20:
                    res.append(Route(s.path, s.stage, "", name, "listed", reason="size"))
                    continue
            res.append(Route(s.path, s.stage, whole, name, "whole"))
            continue
        alias = ALIASES.get(s.path, name)
        if s.kind == "npy":
            ents = [getattr(axes.get(a), "entity", "") for a in s.axes]
            big = real_bytes(s, axes, dims)
            limit = EXPLORER_PATHS["data_volume_max_mb"] * 2 ** 20
            if big is not None and big > limit:
                res.append(Route(s.path, s.stage, "", name, "listed", reason="size"))
                continue
            if "gene" in ents and whole != "xs":
                gi = ents.index("gene")
                if side:
                    res.append(Route(s.path, s.stage, "xg", alias, "slice", "gene", axis=gi))
                elif ents[0] == "dd":
                    res.append(Route(s.path, s.stage, "p", alias, "slice", "dd", axis=0))
                else:
                    res.append(Route(s.path, s.stage, "x", alias, "slice", "gene", axis=gi))
                continue
            first = next(((i, e) for i, e in enumerate(ents) if e in ENTITY_KIND), None)
            if first is not None and whole != "xs":
                kind = ENTITY_KIND[first[1]][side]
                if kind:
                    res.append(Route(s.path, s.stage, kind, alias, "slice", first[1], axis=first[0]))
                    continue
            res.append(Route(s.path, s.stage, whole, name, "whole"))
            continue
        if s.kind in ("parquet", "csv", "tsv"):
            key, ent = _key_entity(s, axes)
            kind = ENTITY_KIND[ent][side] if ent else ""
            if kind and whole != "xs" and not any(c.name == "*" for c in s.columns):
                res.append(Route(s.path, s.stage, kind, alias, "rows", ent, key=key))
                for src, k2, p2 in PROJECTIONS:
                    if src == s.path:
                        c2 = next((c for c in s.columns if c.name == k2), None)
                        ent2 = getattr(c2, "entity", "") or ent
                        res.append(Route(s.path, s.stage, ENTITY_KIND[ent2][side], p2, "rows", ent2, key=k2,
                                         projection=True))
                continue
            res.append(Route(s.path, s.stage, whole, name, "whole"))
            continue
        if s.kind in ("json", "npz", "gmt"):
            res.append(Route(s.path, s.stage, whole, name, "whole"))
            continue
    names = collections.Counter((r.kind, r.part) for r in res if r.form != "listed")
    dup = [k for k, n in names.items() if n > 1]
    if dup:
        raise ValueError(f"explorer routes: {len(dup)} part names used twice: {dup}")
    return res


# ----------------------------------------------------------------------------- inner specs (70-surfaces 6.3)
def _ref(r, s):
    return f"{s.path}" + (f" rows with {r.key} in the file's keys" if r.form == "rows" else
                          f" slice along axis {s.axes[r.axis]} at the file's keys" if r.form == "slice" else
                          " (every row or value)")


def _inner_cols(s, keep_twin=True):
    cols = []
    names = {c.name for c in s.columns if not is_legacy(c)}
    for c in s.columns:
        if is_legacy(c):
            continue
        if c.twin_of and (not keep_twin or c.twin_of not in names):
            c = dataclasses.replace(c, twin_of="", role="value" if c.role == "twin" else c.role,
                                    definition=f"uncorrected twin of {c.twin_of}: {c.definition}")
        cols.append(c)
    return tuple(cols)


def inner_spec(r, s):
    """The FileSpec of one decoded part (path relative to the decoded shard): the source FileSpec with its stored
    columns, role, dtype and definition (70-surfaces 6.3)."""
    common = dict(stage=s.stage, package=s.package, required=False, when="", rows="", partition="",
                  certified_by=s.certified_by,              # layout-dependent build files: certified as their source
                  row_rule=s.row_rule or ("xref" if "/flags/" in "/" + s.path and s.stage in XREF_SOURCES else ""))
    if s.kind == "npy":
        col = s.columns[0]
        if col.twin_of or col.role == "twin":
            col = dataclasses.replace(col, twin_of="", role="value" if col.role == "twin" else col.role,
                                      definition=f"uncorrected twin of {col.twin_of}: {col.definition}")
        if r.dtype:
            col = dataclasses.replace(col, dtype=r.dtype, definition=f"{col.definition} (stored as {r.dtype})")
        if r.form == "slice":
            ax = list(s.axes)
            if r.kind in BLOCK_KINDS:
                ax[r.axis] = BLOCK_AXIS
            else:
                del ax[r.axis]
            if not ax:
                ax = [BLOCK_AXIS]
        else:
            ax = list(s.axes)
        return dataclasses.replace(s, path=f"{r.part}.npy", kind="npy", axes=tuple(ax), columns=(col,),
                                   definition=_ref(r, s), **common)
    if s.kind in ("json",):
        return dataclasses.replace(s, path="meta.json", kind="json", columns=_inner_cols(s), definition=_ref(r, s),
                                   **common)
    if s.kind == "npz":
        return dataclasses.replace(s, path=f"{r.part}.npz", kind="npz", columns=_inner_cols(s, keep_twin=False),
                                   definition=_ref(r, s), **common)
    if s.kind == "gmt":
        return dataclasses.replace(s, path=f"{r.part}.parquet", kind="parquet", columns=_inner_cols(s),
                                   definition=_ref(r, s), **common)
    return dataclasses.replace(s, path=f"{r.part}.parquet", kind="parquet", columns=_inner_cols(s),
                               definition=_ref(r, s), **common)


def _meta_spec(name, stage, cols, definition):
    return FileSpec(path=name, stage=stage, package=PACKAGE, kind="json", definition=definition, columns=tuple(cols))


def header_spec(stage="explorer"):
    """header.json of a decoded shard: the TSF1 header keys other than the byte layout."""
    return _meta_spec("header.json", stage, [
        Col("fmt", "int64", "statistic", "TSF1 format number (1)"),
        Col("id", "string", "text", "the shard id: its path in the volume without '.js'"),
        Col("kind", "string", "text", "the explorer file kind (EXPLORER_PATHS)"),
        Col("run", "string", "option_record", "surfaces.run_id of the run (stamps of every stage and the data "
            "digests)", option="*"),
        Col("part", "json", "text", "split files: {k, of} of this part of a file above file_max_mb", nullable=True),
        Col("part.*", "int64", "text", "split files: part number and number of parts", nullable=True)],
        "the TSF1 header of the shard without its byte layout")


KEYS_META = [
    Col("keys", "json", "key", "the keys of the file's entity in key order (cols, dds, lines, modules, drug ranks, "
        "plates, sets, units)", nullable=True),
    Col("keys.*", "int64", "key", "one key of the file", nullable=True),
    Col("entity", "string", "text", "the entity of the file's keys", nullable=True),
    Col("rest", "string", "text", "rest files (file key -1): the rows of the kind's tables whose key no key table "
        "lists, or that have no key; every keyed kind with tables has one in every run", nullable=True),
    Col("parts", "json", "text", "the parts of the file: part name -> source FileSpec path", nullable=True),
    Col("parts.**", "string", "text", "the source FileSpec path of a part (part names hold dots)", nullable=True),
    Col("wells", "json", "key", "pl files: the wells of the plate (w) in key order", nullable=True),
    Col("wells.*", "int64", "key", "a well of the plate", nullable=True),
    Col("vps", "json", "key", "pl files: the plate-doses of the plate (vp) in key order", nullable=True),
    Col("vps.*", "int64", "key", "a plate-dose of the plate", nullable=True),
    Col("profiles", "json", "key", "pl files: the profiles of the plate's wells in key order", nullable=True),
    Col("profiles.*", "int64", "key", "a profile of the plate", nullable=True),
    Col("dds", "json", "key", "xd files: the drug-doses of the drug in key order", nullable=True),
    Col("dds.*", "int64", "key", "a drug-dose of the drug", nullable=True),
    Col("ddl_value_clipped_float16", "json", "statistic", "x files: values of each DDL slice outside the float16 range "
        "(stored as +-inf), per part", nullable=True),
    Col("ddl_value_clipped_float16.*", "int64", "statistic", "count of one part", nullable=True)]


XREF_KINDS = ("xg", "xd", "xl", "xm", "xu")


def _entity_meta(kind, label_rules=()):
    """meta.json of a keyed file. In the cross-reference kinds the key lists of entities whose rows are made by
    matches of source records (genotype units) are cross-reference values: role xref with the label rules."""
    cols = list(KEYS_META)
    if kind in XREF_KINDS:
        cols = [dataclasses.replace(c, role="xref", label_rule=tuple(label_rules)) if c.name in ("keys", "keys.*")
                else c for c in cols]
    return _meta_spec("meta.json", "explorer", cols, f"the keys and parts of an explorer {kind} file")


# ----------------------------------------------------------------------------- explorer files (6.2, 6.3)
FLAG_MARKS = (r'<[^>]*class="[^"]*tm-flag[^"]*"[^>]*>.*?</',)
OPTION_MARKS = (r"(?m)^Vehicle: .*$", r'<[^>]*class="[^"]*tm-option[^"]*"[^>]*>.*?</')
DATA_VOL = f"{ROOT}/data_*"
WEB = f"{ROOT}/web"

# meta files of the web volume (d/<name>.js): name -> (definition, inner set)
META_FILES = {
    "core": "dims, run_id, stage versions, contracts and options of the stamps, parameters of every stage "
            "(info.json parameters), the per-line z cut of tables with its source, the modules of graph, the row "
            "counts of every source table",
    "flags": "the registry entries of every flag id that occurs in the run (id, level, stage, rule, template, "
             "thresholds in effect) and the code table of the flag id sets of the data files",
    "files": "every source file of the run: its OUT path, bytes, the explorer kind and part that show it, its rows; a "
             "file shown by no part with its bytes and the reason (size above data_volume_max_mb) and the option "
             "that would include it",
    "embed": "embed/components, embed/contexts, embed/broad_components and embed/drugdoses rows",
    "fdr": "relations/fdr_curve.csv rows",
    "docs": "column definitions of every source FileSpec and part (schema), and the docs texts",
    "keys": "labels by key: genes (label, symbol, token_id, ensembl_id), drug-doses, drugs, lines, plates, wells",
    "volumes": "the volumes: name, first path, last path, files, bytes, sha256 of MANIFEST.tsv",
    "hosts": "TAHOE_HOSTS({hosts: {...}}): the base URL of every volume",
    "paths": "EXPLORER_PATHS: the path scheme of every explorer file kind"}


def _tsf(path, inner, definition, required=True, when=""):
    return FileSpec(path=path, stage="explorer", package=PACKAGE, kind="tsf", inner=inner, definition=definition,
                    text_rule="decoded", required=required, when=when,
                    columns=(Col("*", "json", "text", "a TSF1 shard (base64 of zlib of the container) in one "
                             "TAHOE_SHARD line; compared as its decoded parts"),))


def _js(path, inner, definition, required=True):
    return FileSpec(path=path, stage="explorer", package=PACKAGE, kind="js", inner=inner, definition=definition,
                    text_rule="exact", required=required,
                    columns=(Col("*", "json", "text", "one JavaScript call holding a JSON object"),))


DATA_KIND_DEFS = {
    "g": "a gene bucket of 16 tokens (col // 16): the rows of every source table keyed by col, in col order",
    "x": "one token: the slices at the token of every array with a gene axis (per line, per well, per plate, per "
         "slot), the per-line tensor slices as float16",
    "p": "one drug-dose: the rows of every array whose first axis is dd, and of every table keyed by dd",
    "y": "one drug-dose (--line-dd): the per-line tensor slices lfc, lfc_W0, lfc_raw, z, z_unscaled (G x L "
         "float16 each: every corrected array with its twins)",
    "l": "one line: the rows and slices of every source keyed by line",
    "m": "one module: the rows and slices of every source keyed by module",
    "dr": "one drug: the rows and slices of every source keyed by drug_rank",
    "pl": "one plate: the rows and slices of every source keyed by plate, by its wells, plate-doses or profiles",
    "cs": "100 sets of comparisons (cset // 100): the rows and slices of every source keyed by cset",
    "xg": "a gene bucket of cross-reference rows and slices (reference, xref, validation) keyed by col",
    "xd": "one drug: cross-reference rows keyed by drug_rank or by the drug's drug-doses",
    "xl": "every line: cross-reference rows keyed by line",
    "xm": "every module: cross-reference and validation rows keyed by module",
    "xu": "100 genotype units (geno_unit // 100): cross-reference rows keyed by geno_unit"}


def static_filespecs():
    """The FileSpecs of the explorer files that do not depend on the other parts."""
    fs = [
        FileSpec(path=f"{ROOT}/manifest.json", stage="explorer", package=PACKAGE, kind="json",
                 definition="every file of the explorer with its volume, bytes and sha256, the size-guard moves and "
                            "the run id",
                 columns=(Col("format", "int64", "statistic", "manifest format number (2)"),
                          Col("run", "string", "option_record", "surfaces.run_id of the run", option="*"),
                          Col("version", "int64", "statistic", "explorer.VERSION"),
                          Col("assets_sha", "string", "run_fact", "sha256 of the page files copied from "
                              "tahoemap/explorer_app (code, not data)"),
                          Col("volumes", "json", "text", "volume name -> its files", nullable=True),
                          Col("volumes.*", "json", "text", "the files of one volume", nullable=True),
                          Col("volumes.*.*", "json", "label", "one file: path (built from keys), bytes, sha256",
                              label_field="*", entity="gene", nullable=True),
                          Col("volumes.*.*.path", "string", "label", "path in the volume (built from keys; map copies "
                              "and docs by name)", label_field="*", entity="gene"),
                          Col("volumes.*.*.bytes", "int64", "run_fact", "digest of a file compared unit by unit "
                              "elsewhere: its size", unit="bytes"),
                          Col("volumes.*.*.sha256", "string", "run_fact", "digest of a file compared unit by unit "
                              "elsewhere: its sha256"),
                          Col("moves", "json", "text", "parts the size guard moved from web to data_1", nullable=True),
                          Col("moves.*", "json", "text", "one move", nullable=True),
                          Col("moves.*.*", "json", "text", "a field of a move", nullable=True),
                          Col("complete", "bool", "statistic", "every step and the self-check finished, and every "
                              "file was moved into place (false after an in-place update with failures)"),
                          Col("swap_fallback_errors", "json", "text", "in-place update only (R14): every file that "
                              "could not be moved into place, 'explorer/<path>: <error>'", nullable=True),
                          Col("swap_fallback_errors.*", "string", "text", "one file not moved into place",
                              nullable=True))),
        FileSpec(path=f"{ROOT}/*/README.md", stage="explorer", package=PACKAGE, kind="md", text_rule="exact",
                 definition="what the volume holds and where the rest is",
                 columns=(Col("*", "string", "text", "generated text"),)),
        FileSpec(path=f"{ROOT}/*/MANIFEST.tsv", stage="explorer", package=PACKAGE, kind="tsv",
                 definition="every file of the volume: path, bytes, sha256", keys=("path",),
                 columns=(Col("path", "string", "label", "path in the volume (built from keys; docs and map copies "
                              "by name)", label_field="*", entity="gene"),
                          Col("bytes", "int64", "run_fact", "digest of a file compared unit by unit elsewhere: its "
                              "size", unit="bytes"),
                          Col("sha256", "string", "run_fact", "digest of a file compared unit by unit elsewhere: its "
                              "sha256"))),
        FileSpec(path=f"{WEB}/index.html", stage="explorer", package=PACKAGE, kind="html", text_rule="exact",
                 definition="the explorer page (a copy of tahoemap/explorer_app/index.html, or the page that says "
                            "the app is missing)",
                 columns=(Col("*", "string", "run_fact", "page code copied from tahoemap/explorer_app (code, not data; "
                              "its sha256 is the stamp's assets_sha)"),),
                 flag_text_marks=FLAG_MARKS, option_text_marks=OPTION_MARKS),
        FileSpec(path=f"{WEB}/app.js", stage="explorer", package=PACKAGE, kind="js", text_rule="exact",
                 definition="tahoemap/explorer_app/js/*.js joined in name order",
                 columns=(Col("*", "string", "run_fact", "page script copied from tahoemap/explorer_app (code, not "
                              "data; its sha256 is the stamp's assets_sha)"),)),
        FileSpec(path=f"{WEB}/app.css", stage="explorer", package=PACKAGE, kind="css", text_rule="exact",
                 definition="a copy of tahoemap/explorer_app/app.css", required=False,
                 columns=(Col("*", "string", "run_fact", "page style copied from tahoemap/explorer_app (code, not "
                              "data)"),)),
        FileSpec(path=f"{WEB}/docs/*.md", stage="explorer", package=PACKAGE, kind="md", text_rule="exact",
                 required=False, definition="a copy of a file of docs/ (the docs the pages link to)",
                 columns=(Col("*", "string", "run_fact", "documentation text copied from docs/ (code, not data)"),)),
        FileSpec(path=f"{WEB}/map/gene_map.html", stage="explorer", package=PACKAGE, kind="html", inner="map_data",
                 text_rule="exact", required=False,
                 definition="a copy of map/gene_map.html with its data key stamp.explorer_base set to '../'",
                 columns=(Col("*", "string", "text", "page shell"),), flag_text_marks=FLAG_MARKS,
                 option_text_marks=OPTION_MARKS),
        FileSpec(path=f"{WEB}/map/gene_map_data/part_*.js", stage="explorer", package=PACKAGE, kind="js",
                 inner="map_data", text_rule="exact", required=False,
                 definition="a copy of a part file of map/gene_map_data (the part holding stamp with explorer_base "
                            "'../')", columns=(Col("*", "string", "text", "one call holding part of the data"),)),
        FileSpec(path=f"{WEB}/map/gene_map_data/xref.js", stage="explorer", package=PACKAGE, kind="js",
                 inner="map_xref", text_rule="exact", required=False,
                 definition="a copy of map/gene_map_data/xref.js",
                 columns=(Col("*", "json", "xref", "one call holding the cross-reference object"),)),
        FileSpec(path=f"{WEB}/map/gene_map_data/index.json", stage="explorer", package=PACKAGE, kind="json",
                 required=False, definition="a copy of map/gene_map_data/index.json with the bytes and sha256 of "
                                            "the rewritten file",
                 columns=(Col("*", "json", "run_fact", "the map's file list with bytes and sha256 (digests of files "
                              "compared unit by unit elsewhere)"),
                          Col("**", "json", "run_fact", "a key of the map's file list (any depth)"))),
        _js(f"{WEB}/d/paths.js", "explorer_paths", "TAHOE_PATHS({paths: EXPLORER_PATHS}): the path scheme"),
        _js(f"{WEB}/d/volumes.js", "explorer_volumes", "TAHOE_VOLUMES([...]): per volume its name, first path, last "
            "path, files, bytes and the sha256 of its MANIFEST.tsv"),
        _js(f"{WEB}/d/hosts.js", "explorer_hosts", "TAHOE_HOSTS({hosts: {...}}): the base URL of every volume"),
        _tsf(f"{WEB}/d/search/*.js", "explorer_search", "search shard k (cols k x 4096 ..): label, symbol, token_id "
             "and ensembl_id of each token (numeric entities only)"),
        _tsf(f"{DATA_VOL}/d/search/*.js", "explorer_search", "a search shard moved to data_1 by the size guard",
             required=False),
        _tsf(f"{DATA_VOL}/xr/search.js", "explorer_xsearch", "cross-reference search terms by key (loaded when "
             "'search cross-references' is ticked): HGNC names and aliases, Tahoe and ChEMBL drug fields, "
             "genotype records", required=False),
    ]
    for name, d in META_FILES.items():
        if name in ("paths", "volumes", "hosts"):
            continue
        fs.append(_tsf(f"{WEB}/d/{name}.js", f"explorer_{name}", d, required=name not in ("embed", "fdr")))
        if name == "files":
            fs.append(_tsf(f"{DATA_VOL}/d/files*.js", "explorer_files", "d/files.js or a part of it moved to data_1 "
                           "by the size guard", required=False))
    fs.append(_tsf(f"{WEB}/d/files.part*.js", "explorer_files", "a part of d/files.js split above file_max_mb",
                   required=False))
    for kind, d in DATA_KIND_DEFS.items():
        pat = EXPLORER_PATHS["kinds"][kind][0]
        glob = re.sub(r"\{[^}]*\}", "*", pat)
        vol = f"{ROOT}/data_*"
        fs.append(_tsf(f"{vol}/{glob}", f"explorer_{kind}", d, required=False,
                       when="line_dd" if kind == "y" else ""))
    return fs


def _paths_inner():
    return [FileSpec(path="paths.json", stage="explorer", package=PACKAGE, kind="json",
                     definition="EXPLORER_PATHS (the record of schema_parts/explorer_data.py)",
                     columns=(Col("**", "json", "text", "the path scheme record (code, not data)"),))]


def _volumes_inner():
    return [FileSpec(path="data.json", stage="explorer", package=PACKAGE, kind="json",
                     definition="one record per volume",
                     columns=(Col("*.name", "string", "text", "volume name"),
                              Col("*.first", "string", "label", "first path of the volume", label_field="*",
                                  entity="gene"),
                              Col("*.last", "string", "label", "last path of the volume", label_field="*",
                                  entity="gene"),
                              Col("*.files", "int64", "statistic", "files of the volume"),
                              Col("*.bytes", "int64", "run_fact", "digest of the volume's files: their bytes",
                                  unit="bytes"),
                              Col("*.manifest_sha256", "string", "run_fact", "digest of the volume's MANIFEST.tsv")))]


def _hosts_inner():
    return [FileSpec(path="hosts.json", stage="explorer", package=PACKAGE, kind="json",
                     definition="TAHOE_HOSTS({hosts: {volume name: base URL}})",
                     columns=(Col("*", "string", "option_record", "base URL of the volume (--site-url, --data-url "
                                  "with {volume}; '../<volume>/' for the local layout)", option="*"),))]


def _single_meta_inner(name, cols, definition):
    return [_meta_spec("meta.json", "explorer", cols, definition), header_spec()]


def _core_cols():
    return [
        Col("dims", "json", "statistic", "dims of the run (common.dims_of)"),
        Col("dims.*", "int64", "statistic", "one dim (G, N, L, D, DR, P, NP, VP, K)"),
        Col("run", "string", "option_record", "surfaces.run_id of the run", option="*"),
        Col("stages", "json", "text", "stage -> stamp record", nullable=True),
        Col("stages.*", "json", "text", "one stage's record", nullable=True),
        Col("stages.*.version", "int64", "statistic", "stage version of the stamp"),
        Col("stages.*.contract", "string", "statistic", "contract version of the stamp", nullable=True),
        Col("stages.*.options", "json", "option_record", "the options of the stamp", option="*", nullable=True),
        Col("stages.*.options.*", "json", "option_record", "one option of the stamp", option="*", nullable=True),
        Col("stages.*.options.*.**", "json", "option_record", "a list option element", option="*", nullable=True),
        Col("stages.*.vehicle", "json", "option_record", "the vehicle record of the stamp", option="vehicle",
            nullable=True),
        Col("stages.*.vehicle.*", "json", "option_record", "a field of the vehicle record", option="vehicle",
            nullable=True),
        Col("stages.*.vehicle.matched.*", "string", "label", "a vehicle label", entity="drug", label_field="drug",
            nullable=True),
        Col("parameters", "json", "statistic", "stage -> info.json parameters", nullable=True),
        Col("parameters.*", "json", "statistic", "one stage's parameters", nullable=True),
        Col("parameters.*.*", "json", "statistic", "one parameter's value", nullable=True),
        Col("parameters.*.*.*", "json", "statistic", "a field of one parameter record", nullable=True),
        Col("parameters.*.*.**", "json", "statistic", "a deeper field of one parameter record (keys may hold dots)",
            nullable=True),
        Col("line_z_threshold", "json", "statistic", "tables/info.json line_z_threshold, or 'not recorded'",
            nullable=True),
        Col("line_z_threshold.*", "json", "statistic", "a field of the record", nullable=True),
        Col("modules", "json", "key", "the modules of graph/modules.parquet", nullable=True),
        Col("modules.*", "int64", "key", "a module"),
        Col("rows", "json", "statistic", "rows of every source table (OUT path -> rows)", nullable=True),
        Col("rows.**", "int64", "statistic", "rows of one source table (its OUT path holds dots; tables whose "
            "FileSpec has certified_by are left out: their rows follow the run's layout)"),
        Col("inputs_absent", "json", "text", "sources declared but absent in this run", nullable=True),
        Col("inputs_absent.*", "string", "text", "one absent source", nullable=True),
        Col("vehicle_rule", "string", "option_record", "the vehicle rule in force", option="vehicle"),
        Col("explorer_version", "int64", "statistic", "explorer.VERSION")]


def _flags_inner():
    return [
        _meta_spec("meta.json", "explorer", [
            Col("ids", "json", "flag_record", "flag id -> registry entry of every id in the run", nullable=True),
            Col("ids.*", "json", "flag_record", "one id's entry", nullable=True),
            Col("ids.*.*", "json", "flag_record", "a field of the entry (level, stage, rule, template, thresholds)",
                nullable=True),
            Col("ids.*.*.*", "json", "flag_record", "an element of a field", nullable=True),
            Col("ids.*.*.*.*", "json", "flag_record", "an element of a threshold record", nullable=True),
            Col("codes", "json", "flag", "code -> flag id set (the codes of the data files' flag_ids columns)",
                nullable=True),
            Col("codes.*", "json", "flag", "one id set", nullable=True),
            Col("codes.*.*", "string", "flag", "one id of a set", nullable=True)],
            "the flag registry entries of the ids in the run and the code table of flag id sets"),
        header_spec()]


def _files_inner(label_rules=()):
    t = FileSpec(path="files.parquet", stage="explorer", package=PACKAGE, kind="parquet",
                 definition="one row per source file", keys=("path",),
                 columns=(Col("path", "string", "text", "OUT path of the source file"),
                          Col("stage", "string", "text", "stage that writes it"),
                          Col("bytes", "int64", "run_fact", "size of the source file", unit="bytes"),
                          Col("kind", "string", "text", "explorer kind that shows it ('' when listed only)"),
                          Col("part", "string", "text", "part name inside the files of that kind"),
                          Col("form", "string", "text", "rows, slice or whole (shown by a part); listed (shown by "
                              "no part: size above data_volume_max_mb); text, legacy or run_fact (no data unit to "
                              "show: a text file, legacy units only, run facts only)"),
                          Col("rows", "int64", "statistic", "rows of a table (-1 for arrays, JSON, flag files and "
                              "files whose FileSpec has certified_by: their rows follow the run's layout, so they are "
                              "counted in their certified parts only)"),
                          Col("flag_rows", "int64", "flag_tally", "rows of a flag record table or slices of a "
                              "flag mask of a numeric stage (-1 for other files; the records of cross-reference "
                              "flags are in their parts)"),
                          Col("xref_rows", "int64", "xref", "rows (tables) or slices (arrays) of a cross-reference "
                              "file (reference, xref, validation; -1 for other files)",
                              label_rule=tuple(label_rules)),
                          Col("reason", "string", "text", "files shown by no part: why (listed: size above "
                              "data_volume_max_mb and where the file is published; text, legacy, run_fact: the "
                              "kind of file or units)"),
                          Col("real_bytes", "int64", "statistic", "bytes of the source at REAL_DIMS (-1 when not "
                              "projected)", unit="bytes")))
    return [t, _meta_spec("meta.json", "explorer", [Col("n_files", "int64", "statistic", "source files listed"),
                                                     Col("n_listed", "int64", "statistic", "files shown by no part")],
                          "counts of the source file list"), header_spec()]


def _docs_inner():
    t = FileSpec(path="cols.parquet", stage="explorer", package=PACKAGE, kind="parquet",
                 definition="one row per unit of every source FileSpec", keys=("path", "column"),
                 columns=(Col("path", "string", "text", "FileSpec path"),
                          Col("column", "string", "text", "column name, JSON key path or array values"),
                          Col("dtype", "string", "text", "declared dtype"),
                          Col("role", "string", "text", "schema role"),
                          Col("unit", "string", "text", "unit"),
                          Col("definition", "string", "text", "the FileSpec definition")))
    f = FileSpec(path="files.parquet", stage="explorer", package=PACKAGE, kind="parquet",
                 definition="one row per source FileSpec", keys=("path",),
                 columns=(Col("path", "string", "text", "FileSpec path"),
                          Col("stage", "string", "text", "stage"),
                          Col("definition", "string", "text", "the FileSpec definition")))
    d = FileSpec(path="texts.parquet", stage="explorer", package=PACKAGE, kind="parquet",
                 definition="the docs files the pages show", keys=("name",),
                 columns=(Col("name", "string", "text", "file name under docs/"),
                          Col("text", "string", "text", "its text")))
    return [t, f, d, _meta_spec("meta.json", "explorer", [Col("n_cols", "int64", "text", "rows of cols")],
                                "counts"), header_spec()]


def _search_inner():
    t = FileSpec(path="tokens.parquet", stage="explorer", package=PACKAGE, kind="parquet",
                 definition="label, symbol, token_id and ensembl_id of each token of the shard (cols k x 4096 ..)",
                 keys=("col",), tie_group="gene_key_tie_group",
                 columns=(Col("col", "int64", "key", "token index", entity="gene"),
                          Col("label", "string", "label", "tables/genes label: symbol; 'symbol (ensembl_id)' where "
                              "the symbol is shared", entity="gene", label_field="*"),
                          Col("symbol", "string", "label", "keys/genes symbol (';'-joined when several)",
                              entity="gene", label_field="symbol", key_list=";", multiset=True, nullable=True),
                          Col("token_id", "int64", "label", "token_id", entity="gene", label_field="token_id"),
                          Col("ensembl_id", "string", "label", "keys/genes ensembl_id (';'-joined when several)",
                              entity="gene", label_field="ensembl_id", key_list=";", multiset=True, nullable=True),
                          Col("gene_key_tie_group", "int64", "tie", "keys/genes gene_key_tie_group")))
    return [t, _meta_spec("meta.json", "explorer", [Col("k", "int64", "key", "the shard number (col // 4096)"),
                                                     Col("col_lo", "int64", "key", "first col"),
                                                     Col("col_hi", "int64", "key", "last col")],
                          "the cols of the shard"), header_spec()]


def _xsearch_inner(label_rules=()):
    t = FileSpec(path="terms.parquet", stage="xref", package=PACKAGE, kind="parquet", row_rule="xref",
                 definition="one row per distinct (entity, key, field, term) cross-reference term",
                 keys=("entity", "key", "field"),
                 columns=(Col("entity", "string", "text", "gene, drug or line"),
                          Col("key", "int64", "key_ref", "col, drug_rank or line",
                              entity_by=("entity", {"gene": "gene", "drug": "drug", "line": "line"})),
                          Col("field", "string", "text", "source file and column of the term (pair tables: "
                              "'<file>:<column a>|<column b>' for a sided pair of columns, each value under its own "
                              "side's key)"),
                          Col("term", "string", "xref", "the term as stored (a list cell joined by '; ')",
                              label_rule=tuple(label_rules))))
    return [t, _meta_spec("meta.json", "explorer", [Col("n_terms", "int64", "xref", "rows of terms",
                                                         label_rule=tuple(label_rules))],
                          "counts"), header_spec()]


# ----------------------------------------------------------------------------- the lazy records
class _State:
    busy = False
    key = None
    value = None
    error = ""


def _merged_others():
    """The merged schema of the other parts (this part's dynamic records left out) and every flag FileSpec."""
    from tahoemap import flags, schema
    base = schema._merged_parts()           # re-enters _build: the static records only (no recursion)
    specs = [s for s in base.specs if s.package != PACKAGE]
    try:
        specs += [s for s in flags.file_specs() if s.package != PACKAGE]
    except Exception:  # noqa: BLE001 - no registry: the flag files are not routed
        pass
    return specs, dict(base.axes)


def build_records(specs, axes):
    """(FileSpecs, inner spec sets) of the explorer for the source FileSpecs and axes."""
    from tahoemap import common
    rts = routes(specs, axes, common.REAL_DIMS)
    by_path = {}
    for s in specs:
        by_path.setdefault(s.path, s)
    lrs = sorted({x for s in specs if s.stage in XREF_SOURCES for c in s.columns if c.role == "xref"
                  for x in ((c.label_rule,) if isinstance(c.label_rule, str) else tuple(c.label_rule)) if x})
    fs = []
    inner = collections.defaultdict(list)
    for r in rts:
        if r.form == "listed":
            continue
        s = by_path[r.src]
        if r.kind in ("t", "xv", "xs"):
            name = r.part
            pat = EXPLORER_PATHS["kinds"][r.kind][0].replace("{name}", whole_name(r, name))
            set_name = f"explorer_{r.kind}:{name}"
            fs.append(_tsf(f"{ROOT}/data_*/{pat}", set_name, f"the whole of {r.src} ({s.definition})",
                           required=False, when=s.when if s.when else ""))
            if "*" not in name and "{" not in name:     # its parts when split above file_max_mb
                fs.append(_tsf(f"{ROOT}/data_*/{pat[:-3]}.part*.js", set_name, f"a part of the whole of {r.src} "
                               "split by rows above file_max_mb", required=False, when=s.when if s.when else ""))
            spec = inner_spec(r, s)
            inner[set_name].append(spec)
            inner[set_name].append(header_spec(s.stage))
            if spec.path != "meta.json":
                inner[set_name].append(_meta_spec("meta.json", "explorer", KEYS_META, "the parts of the file"))
            continue
        inner[f"explorer_{r.kind}"].append(inner_spec(r, s))
    for kind in DATA_KIND_DEFS:
        lst = inner[f"explorer_{kind}"]
        if not any(x.path == "meta.json" for x in lst):
            lst.append(_entity_meta(kind, lrs))
        if not any(x.path == "header.json" for x in lst):
            lst.append(header_spec())
    # y (--line-dd): per drug-dose slices of the per-line tensor
    for src, part in LINE_DD.items():
        s = by_path.get(src)
        if s is not None:
            r = Route(src, s.stage, "y", part, "slice", "dd", axis=1, dtype=DDL_STORED)
            inner["explorer_y"].append(inner_spec(r, s))
    for rel, web in COPIED_TEXTS.items():
        s = by_path.get(rel)
        if s is not None:
            fs.append(dataclasses.replace(s, path=f"{WEB}/{web}", stage="explorer", package=PACKAGE, required=False,
                                          definition=f"a copy of {rel} as written (shown as text; 70-surfaces 6.1): "
                                                     f"{s.definition}"))
    # d/ meta files
    inner["explorer_paths"] = _paths_inner()
    inner["explorer_volumes"] = _volumes_inner()
    inner["explorer_hosts"] = _hosts_inner()
    inner["explorer_core"] = _single_meta_inner("core", _core_cols(), "dims, run, stamps, parameters, counts")
    inner["explorer_flags"] = _flags_inner()
    inner["explorer_files"] = _files_inner(lrs)
    inner["explorer_docs"] = _docs_inner()
    inner["explorer_search"] = _search_inner()
    inner["explorer_xsearch"] = _xsearch_inner(lrs)
    keys = []
    for rel, part in KEYS_SOURCES:
        s = by_path.get(rel)
        if s is not None:
            keys.append(inner_spec(Route(rel, s.stage, "meta", part, "whole"), s))
    keys.append(_meta_spec("meta.json", "explorer", [Col("tables", "json", "text", "the key tables held"),
                                                     Col("tables.*", "string", "text", "one key table's source path")],
                           "the key tables of the file"))
    keys.append(header_spec())
    inner["explorer_keys"] = keys
    for name, srcs in META_SOURCES.items():
        lst = []
        for rel in srcs:
            s = by_path.get(rel)
            if s is not None:
                lst.append(inner_spec(Route(rel, s.stage, "meta", part_name(rel), "whole"), s))
        lst.append(_meta_spec("meta.json", "explorer", KEYS_META, "the parts of the file"))
        lst.append(header_spec())
        inner[f"explorer_{name}"] = lst
    return fs, dict(inner), rts


# run texts copied into the web volume as they are and shown as text (70-surfaces 6.1): OUT path -> web path; the
# copy's FileSpec is the source's (text rule and marks) at the web path
COPIED_TEXTS = {"validation/report.md": "validation/report.md"}

# the key tables copied into d/keys.js (labels of every entity by key; R7)
KEYS_SOURCES = (("atlas/effects/keys/genes.parquet", "genes"), ("atlas/effects/keys/dds.parquet", "dds"),
                ("atlas/effects/keys/drugs.parquet", "drugs"), ("atlas/effects/keys/lines.parquet", "lines"),
                ("atlas/effects/keys/plates.parquet", "plates"), ("atlas/effects/keys/wells.parquet", "wells"))
# the d/ meta files that copy whole sources (70-surfaces 6.3)
META_SOURCES = {"embed": ("embed/components.parquet", "embed/contexts.parquet", "embed/broad_components.parquet",
                          "embed/drugdoses.parquet"),
                "fdr": ("relations/fdr_curve.csv",)}


def _build():
    from tahoemap import flags, schema
    try:
        key = (schema._parts_key(), flags.registry_key())
    except Exception:  # noqa: BLE001
        key = None
    if _State.value is not None and _State.key == key:
        return _State.value
    if _State.busy:
        return None
    _State.busy = True
    try:
        specs, axes = _merged_others()
        axes.update({a.name: a for a in AXES})
        fs, inner, rts = build_records(specs, axes)
        _State.value = (static_filespecs() + fs, inner, rts)
        _State.error = ""
    except Exception as e:  # noqa: BLE001 - the schema loads; test_explorer_rules reports the error
        _State.value = (static_filespecs(), {}, [])
        _State.error = f"{type(e).__name__}: {e}"
    finally:
        _State.busy = False
    _State.key = key
    return _State.value


def build_error() -> str:
    _build()
    return _State.error


def route_list() -> list:
    v = _build()
    return list(v[2]) if v else []


class _LazySeq(collections.abc.Sequence):
    def _v(self):
        v = _build()
        return v[0] if v is not None else static_filespecs()

    def __getitem__(self, i):
        return self._v()[i]

    def __len__(self):
        return len(self._v())


class _LazyMap(collections.abc.Mapping):
    def _v(self):
        v = _build()
        return v[1] if v is not None else {}

    def __getitem__(self, k):
        return self._v()[k]

    def __iter__(self):
        return iter(self._v())

    def __len__(self):
        return len(self._v())


FILESPECS = _LazySeq()
INNER_SPECS = _LazyMap()

# ----------------------------------------------------------------------------- options, parameters, xref uses
OPTIONS = [
    Option(flags=("--with-line-dd", "--line-dd"), dest="line_dd", result=("explorer",), switch=("--with-line-dd",
           "--no-line-dd"), package=PACKAGE,
           kwargs={"action": "store_true", "default": False, "_group": "explorer",
                   "help": "explorer: also the y/ files (per drug-dose, every token's lfc and z in every line with "
                           "their twins lfc_W0, lfc_raw, z_unscaled, float16) in the volumes data_dd_<k>; export "
                           "--explorer: publish them too",
                   "_off_help": "explorer: without the y/ files again after an earlier --with-line-dd"}),
    Option(flags=("--data-url",), dest="data_url", result=("explorer",), package=PACKAGE,
           kwargs={"default": None, "_group": "explorer",
                   "help": "explorer: the base URL of the data volumes, with {volume} for the volume name (default: "
                           "https://raw.githubusercontent.com/OWNER/REPO-data-<k>/main/ for volume data_<k> of this "
                           "code's repository: the repositories export --explorer names)"}),
    Option(flags=("--no-split",), dest="no_split", package=PACKAGE, commands=("export",),
           kwargs={"action": "store_true",
                   "help": "export: list files above --max-file-mb as left out (with bytes and reason) instead of "
                           "splitting them into <name>.part<k> files"}),
    Option(flags=("--hash",), dest="hash", package=PACKAGE, commands=("export",),
           kwargs={"action": "store_true",
                   "help": "export: compare unchanged files by sha256 too (not only size and time) and hash the "
                           "release assets"}),
]


def _pp(name, attr, definition, unit):
    return Param(name=name, stage="explorer", module="tahoemap.explorer", attr=attr, definition=definition, unit=unit,
                 package=PACKAGE, kind="method")


PARAMS = [
    _pp("explorer_bucket", "BUCKET", "tokens per gene bucket file (g/, xr/g/)", "tokens"),
    _pp("explorer_zlib_level", "ZLIB_LEVEL", "zlib level of the TSF1 shards", "level"),
    _pp("explorer_pages_max_mb", "PAGES_MAX_MB", "the most the web volume holds before the size guard moves parts "
        "to data_1", "MiB"),
    _pp("explorer_file_warn_mb", "FILE_WARN_MB", "a file above this size is reported", "MiB"),
    _pp("explorer_file_max_mb", "FILE_MAX_MB", "a file above this size is split by rows into parts", "MiB"),
    _pp("explorer_max_entries", "MAX_ENTRIES", "entries per folder at most", "entries"),
    _pp("explorer_max_path", "MAX_PATH", "characters of a path inside its volume at most", "characters"),
    _pp("explorer_self_check_every", "SELF_CHECK_EVERY", "the self-check decodes every n-th data file", "files"),
    _pp("explorer_data_volume_max_mb", "DATA_VOLUME_MAX_MB", "the most one data volume holds (a GitHub repository "
        "stays below 5 GB); a source above it is listed in d/files.js", "MiB"),
]

XREF_USES = [
    XrefUse(consumer="tahoemap.explorer", reads=("reference/**", "xref/**"), columns=("*",)),
    XrefUse(consumer="tahoemap.export", reads=("reference/**", "xref/**"), columns=()),
]
