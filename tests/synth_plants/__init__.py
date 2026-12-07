"""Plug-in API of the synthetic generator (tests/make_synthetic_tahoe.py; 80-harness-docs 4.2).

A package that needs planted signals adds `tests/synth_plants/<pkg_module>.py` defining any of the hooks below.
The generator loads every plug-in module of this folder (option `--plants all`, the default), or the ones named
(`--plants core,tables`), in sorted module order, after its own steps. A plug-in draws only from `GenCtx.rng`, which
is seeded by (seed, the plant's stream, parts) with a stream inside `STREAMS[package]`, never from the generator's
own streams, so loading a plug-in never changes another plant's draws or a byte of the cells it does not edit.

Hooks (each optional):
    PLANTS: list[Plant]
    def design(ctx: GenCtx) -> None                              # adds drugs, doses, wells, lines to ctx.design
    def well(ctx: GenCtx, plate: str, slot: int, cells: dict) -> None   # edits one well's cells in place
    def metadata(ctx: GenCtx, tables: dict[str, pd.DataFrame]) -> None   # edits the metadata tables in place
    def files(ctx: GenCtx, data_dir: str) -> None                 # writes extra source files
    def truth(ctx: GenCtx) -> dict                                # numbers-only truth section, base identities

`cells` of the well hook: {"counts": float32 array cells x genes of the base genes (ctx.genes order), "added":
float32 array cells x tokens added by GenCtx.add_tokens (zeros unless a hook fills them), "line": int array (index
into ctx.lines), "drug": label, "conc": float, "plate": plate label, "slot": 1..96}.
Each plug-in's truth() is written to truth["plants"][<module>]; a key collision between modules raises.
`keys.label_free_seed` is not used in test code (HARNESS-DOCS-N06): plants use ctx.rng.
"""

import dataclasses
import importlib
import os
import pkgutil

import numpy as np

API_VERSION = 1
STREAMS = {"harness": range(1100, 1200), "core": range(2000, 2100), "tables": range(2100, 2200),
           "space": range(2200, 2300), "comparisons": range(2300, 2400), "xref": range(2400, 2500),
           "validate-genotype": range(2500, 2600), "reference": range(2600, 2700)}
KINDS = ("expression", "cells", "wells", "metadata", "files")
HOOKS = ("design", "well", "metadata", "files", "truth")


@dataclasses.dataclass(frozen=True)
class Plant:
    name: str            # unique, snake_case
    package: str
    stream: int          # inside STREAMS[package]
    kind: str            # "expression" | "cells" | "wells" | "metadata" | "files"
    description: str     # numbers only: genes, lines, doses, fold, cells_x, wells (A5)


class PlantError(ValueError):
    pass


class GenCtx:
    """What a plug-in sees of the generation. `design` holds the generator's design objects (lists and dicts are
    the generator's own, so an edit is seen by later steps): drugs, lines, layout, genes, plate_names, plate_dose."""

    def __init__(self, seed, design, genes, token_ids, lines, drugs, next_token, base_barcodes=None):
        self.seed = int(seed)
        self.design = design
        self.genes = genes
        self.token_ids = token_ids
        self.lines = lines
        self.drugs = drugs
        self._next_token = int(next_token)
        self._base_barcodes = base_barcodes
        self.added_symbols = []
        self.added_tokens = []
        self.added_owner = []
        self.module = ""
        self._n_barcodes = 0
        self.plant = None                      # the Plant whose hook runs now (set by the generator)

    def rng(self, *parts):
        """np.random.default_rng([seed, plant.stream, *parts]) of the plant whose hook runs now."""
        if self.plant is None:
            raise PlantError("ctx.rng is available inside a plant's hook only (PLANTS names its stream)")
        return np.random.default_rng([self.seed, int(self.plant.stream)] + [int(p) for p in parts])

    def new_barcodes(self, n):
        """n barcodes never equal to a base barcode (round-1 well 99 is never used by the base generator)."""
        out = []
        for _ in range(int(n)):
            k = self._n_barcodes
            self._n_barcodes += 1
            out.append(f"99_{k // 192 % 192 + 1:03d}_{k % 192 + 1:03d}-lib_{9000 + k // (192 * 192)}")
        return out

    def add_tokens(self, symbols):
        """Token ids for new gene symbols, appended after the base and the harness's added tokens."""
        ids = []
        for s in symbols:
            ids.append(self._next_token)
            self.added_symbols.append(str(s))
            self.added_tokens.append(self._next_token)
            self.added_owner.append(self.module)
            self._next_token += 1
        return ids


def available():
    """Module names of the plug-ins in this folder (sorted)."""
    here = os.path.dirname(os.path.abspath(__file__))
    return sorted(m.name for m in pkgutil.iter_modules([here]) if not m.name.startswith("_"))


def load(spec="all"):
    """The plug-in modules named by --plants: "all" (every module here), "core" (synth_plants/core.py) or a comma
    list of package names (`-` is `_` in module names). Validates PLANTS (unique names, streams in range, kinds)."""
    names = available()
    if spec in (None, "", "all"):
        want = names
    elif spec == "none":
        want = []
    else:
        want = []
        for p in str(spec).split(","):
            m = p.strip().replace("-", "_")
            if not m:
                continue
            if m not in names:
                raise PlantError(f"--plants: no plug-in tests/synth_plants/{m}.py (have: {', '.join(names) or 'none'})")
            want.append(m)
        want = sorted(set(want))
    mods = []
    seen = {}
    for m in want:
        mod = importlib.import_module(f"{__name__}.{m}")
        for pl in getattr(mod, "PLANTS", []):
            if not isinstance(pl, Plant):
                raise PlantError(f"{m}: PLANTS entries must be Plant records")
            if pl.name in seen:
                raise PlantError(f"plant name {pl.name} in {m} and {seen[pl.name]}")
            seen[pl.name] = m
            rng_ok = pl.package in STREAMS and pl.stream in STREAMS[pl.package]
            if not rng_ok:
                raise PlantError(f"{m}: plant {pl.name} stream {pl.stream} outside STREAMS[{pl.package!r}]")
            if pl.kind not in KINDS:
                raise PlantError(f"{m}: plant {pl.name} kind {pl.kind!r} not in {KINDS}")
        mods.append(mod)
    return mods


def plant_of(mod):
    """The first Plant of a module (its stream seeds ctx.rng during the module's hooks)."""
    pl = getattr(mod, "PLANTS", [])
    return pl[0] if pl else None


def call(ctx, mod, hook, *args):
    fn = getattr(mod, hook, None)
    if fn is None:
        return None
    prev, prev_m = ctx.plant, ctx.module
    ctx.plant, ctx.module = plant_of(mod), mod.__name__.rsplit(".", 1)[-1]
    try:
        return fn(ctx, *args)
    finally:
        ctx.plant, ctx.module = prev, prev_m
