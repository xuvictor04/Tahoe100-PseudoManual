"""The parts of the xref stage (50-reference-xref 3): effects (published-list modules, cell-cycle fit), crossref
(gene pairs, drugs, drug-dose pairs, drug-target comparisons) and, from round 6, genotype. Each part module defines
CONTRACT, PART_VERSION, run_part(out, opts) and need_part(dims, opts); tahoemap.xref runs them in their registered
order (xref_registry.parts())."""

CONTRACT = "2.0.0"

import datetime
import os
import time

from .. import common, schema
from .. import tlib as tl


def info_base(part, module, opts) -> dict:
    """The keys every part's info dict starts with (50-reference-xref 3.1): part, part_version, contract, options in
    force and the part's method parameters (schema.parameters_record of stage xref, the part module's only)."""
    mod_name = module.__name__
    pars = {p.name: schema.param(p.name) for p in sorted(schema._merged_parts().params.values(), key=lambda p: p.name)
            if p.stage == "xref" and p.module == mod_name and p.kind == "method"}
    return {"part": part, "part_version": int(module.PART_VERSION), "contract": module.CONTRACT,
            "options": {"with_suite_lists": bool(getattr(opts, "with_suite_lists", False)),
                        "with_tahoe_de": bool(getattr(opts, "with_tahoe_de", False)),
                        "memory_gb": getattr(opts, "memory_gb", None)},
            "rows": {}, "inputs_used": {}, "parameters": pars, "counts": {}, "temporaries_left": []}


def info_finish(info, t0) -> dict:
    """Adds the run facts finished, minutes and peak_rss_mb."""
    info["finished"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    info["minutes"] = round((time.time() - t0) / 60.0, 3)
    info["peak_rss_mb"] = common.peak_rss_mb()
    return info


def input_status(out, rel) -> str:
    """'ok' when the OUT-relative file exists, else 'absent'."""
    return "ok" if os.path.exists(os.path.join(out, *rel.split("/"))) else "absent"


def read_block(path, index):
    """A copy of arr[index] of an .npy file read through a map opened and closed for this read, so no page of the file
    stays mapped (resident) after it (review XR-1, XR-4)."""
    import numpy as np
    m = np.load(path, mmap_mode="r")
    try:
        v = m[index]
        return np.array(v) if np.may_share_memory(v, m) else np.asarray(v).view(np.ndarray)
    finally:
        common.close_memmap(m)
        del m


FLAG_SET_FRACTION = 0.05    # share of its evaluated positions a flag record is estimated to hold (disk_bytes)


def flag_disk(dims, part, opts, sizes=None, evaluated=None):
    """(disk_bytes, disk_bound) of the flag files of xref/<part>/flags at dims (review XR-5): a dense mask is exact
    (one byte per position plus the header); a record file (the set positions only) is estimated at FLAG_SET_FRACTION
    of the positions it can hold, with the bound at every evaluated position. `sizes` gives axes sized by the data
    (dt_test, xmodule, module); `evaluated` {level: positions} the levels evaluated on fewer positions than the level
    (the gene pairs). Flags of the suite lists count only with --with-suite-lists."""
    import numpy as np
    from .. import flags
    sch = schema._merged_parts()
    sizes, evaluated = dict(sizes or {}), dict(evaluated or {})
    suite = bool(getattr(opts, "with_suite_lists", False))
    disk, bound = {}, {}
    own = f"{common.STAGE_DIRS['xref']}/{part}/flags"
    for fid in flags.ids(stage="xref"):
        e = flags.entry(fid)
        folder = flags.flag_folder(fid)
        if folder != own or (str(e.source).startswith("suite_list") and not suite):
            continue
        n = 1
        for a in e.level:
            v = sizes.get(a)
            n *= int(v if v is not None else (schema.dims_expr(str(sch.axes[a].size), dims) or 1))
        dense = n <= flags.storage_dense_max()
        if dense:
            disk[f"{folder}/{fid}.npy"] = n + tl.NPY_HEADER
        if e.fields or not dense:
            row = 4 * len(e.level) + sum(np.dtype(f["dtype"]).itemsize for f in e.fields.values())
            n_ev = min(n, int(evaluated.get(tuple(e.level), n)))
            k = f"{folder}/{fid}_record.parquet"
            disk[k] = tl.RECORD_FIXED + int(FLAG_SET_FRACTION * n_ev * row)
            bound[k] = tl.RECORD_FIXED + n_ev * row
    return disk, bound


def remove_temp(path, info) -> None:
    """Removes a temporary file; one that cannot be removed (in use) is named in info['temporaries_left']."""
    if not os.path.exists(path):
        return
    try:
        common.remove_file(path)
    except OSError as e:
        tl.log(f"xref: temporary {path} not removed ({e})")
        info.setdefault("temporaries_left", []).append(path)
