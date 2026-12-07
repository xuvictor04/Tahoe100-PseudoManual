"""Plants of package tables (plan/spec/20-tables.md 9.1) for the shared fixture of run_tests.py.

The generator already plants what the tables checks read: the neighbouring-well copy (truth "neighbour_copy": the
source drug's genes copied into a touching well at 0.5 uM and at 5 uM), the KRAS-line drug (truth
"direction.kras_g12_selectivity"), the raiser and lowering drug-doses (truth "planted_drug_effects_top_dose"). This
module re-declares them by name (no hook touches them) and adds one plant:

    nb_dose_k   two filler drugs Y and X with 5 uM wells that touch: Y carries the neighbour source's genes (NB_UP x
                2.5, NB_DOWN x 0.4, the generator's own NB gene sets) at every dose; X's 5 uM wells carry them x
                copy (2.5 ** 0.7, 0.4 ** 0.7), except 4 of the NB_UP genes, which are raised x 8; X's 0.5 uM wells
                raise the same 4 genes x 8. The pair (X 5 uM, Y 5 uM) then resembles (F7), and X's lower dose moves
                4 of the top 10 shared tokens (F10, dose_k 4).

The generator's layout has no filler without a role whose 5 uM well touches the neighbour source's 5 uM wells, so the
plant brings its own source Y (the spec's "lower dose of the top-dose copy drug" would turn the planted top-dose copy
from F9 into F10, and the two flags exclude each other). Y and X are chosen by a fixed rule (no random draw): drugs of
the generator's own inert list (truth method_v3.inert_drugs) without its first three entries (test_core_rules uses
them) and without the neighbour trio; pairs whose wells touch on a 5 uM plate and touch no well of the neighbour trio
on any plate; pairs outside the row-loss plant first, then more touching 5 uM plates, then X, Y by name. Counts are
edited with draws from this plant's stream only.
"""

import sys

import numpy as np

from . import Plant

PLANTS = [
    Plant("nb_dose_k", "tables", 2100, "cells", "2 drugs, 60 genes at 3 doses and x0.7 at 5 uM, 4 genes x8 at 0.5 "
                                                 "and 5 uM"),
    # declared only (the generator plants them; no hook of this module touches them)
    Plant("nb_copy", "tables", 2101, "cells", "2 drug-doses (0.5 and 5 uM), 60 genes, copy_x 0.7 or 1.0"),
    Plant("kras_line_drug", "tables", 2102, "expression", "1 drug, 2 doses, the KRAS codon-12 lines"),
    Plant("raiser_lowering", "tables", 2103, "expression", "7 drugs at 5 uM, 6 genes"),
]
DOSE_TOP, DOSE_LOW = 5.0, 0.5
COPY_X = 0.7
N_LOW = 4                  # NB_UP genes the lower dose moves
FOLD_LOW = 8.0             # their fold at both doses of X
ROWS = "ABCDEFGH"
_STATE = {}


def _well_name(slot):
    return f"{ROWS[(slot - 1) // 12]}{(slot - 1) % 12 + 1}"


def _rc(slot):
    return (slot - 1) // 12, (slot - 1) % 12


def _generator_module():
    for m in list(sys.modules.values()):
        if all(hasattr(m, a) for a in ("PLANTED_DRUGS", "RESERVED", "FAILED_DRUG", "NB_COPY", "NB_COPY_ONE")):
            return m
    return None


def _inert(ds, gen):
    """The generator's own inert list (truth method_v3.inert_drugs): no planted effect, no private signature, no
    role."""
    special = set()
    if gen is not None:
        for a in ("PLANTED_DRUGS", "HDAC", "MTORI", "GLUCO", "STATINS", "CDK46"):
            special |= set(getattr(gen, a, ()) or ())
        special |= {getattr(gen, "FAILED_DRUG", None), "Carbamazepine"}
    reserved = set(getattr(gen, "RESERVED", ()) or ()) if gen is not None else set()
    private = set(getattr(ds, "private", {}) or {})
    roles = set(getattr(ds, "role_drugs", ()) or ())
    return [d for d in ds.drugs if d not in special and d not in private and d not in reserved
            and d not in (getattr(ds, "coloc2_x", None), getattr(ds, "coloc2_y", None)) and d not in roles]


def design(ctx):
    ds = ctx.design.get("design")
    if ds is None or not hasattr(ds, "nb_src"):
        return
    gen = _generator_module()
    P = ds.P
    top = [p for p in range(P) if ds.plate_dose[p] == DOSE_TOP]

    def slots(p, d):
        return [s for s, v in ds.layout[p].items() if v[0] == d]

    def touch(p, a, b):
        return [(x, y) for x in slots(p, a) for y in slots(p, b)
                if max(abs(_rc(x)[0] - _rc(y)[0]), abs(_rc(x)[1] - _rc(y)[1])) == 1]
    trio = [ds.nb_src, ds.nb_dst, ds.nb_top_dst]
    cand = [d for d in _inert(ds, gen)[3:] if d not in trio]
    rows = set(getattr(ds, "row_drugs", ()) or ())
    best = None
    for x in sorted(cand):
        for y in sorted(cand):
            if x == y:
                continue
            hit = [(p, a, b) for p in top for a, b in touch(p, x, y)]
            if not hit:
                continue
            if any(touch(p, d, t) for p in range(P) for d in (x, y) for t in trio):
                continue
            n_pl = len({p for p, _a, _b in hit})
            key = (x in rows or y in rows, -n_pl, x, y)
            if best is None or key < best[0]:
                best = (key, x, y, hit, n_pl)
    if best is None:
        return
    _k, x_drug, y_drug, hit, n_pl = best
    up = [int(c) for c in ds.plant_genes["NB_UP"]]
    down = [int(c) for c in ds.plant_genes["NB_DOWN"]]
    low = sorted(up)[:N_LOW]
    fac_src = {c: float(f) for c, f in ds.nb_fold.items()}
    fac_top = {c: float(f) ** COPY_X for c, f in ds.nb_fold.items()}
    fac_top.update({c: FOLD_LOW for c in low})
    fac_low = {c: FOLD_LOW for c in low}
    names = ds.plate_names
    wells = {}
    for p in range(P):
        for s in slots(p, y_drug):
            wells[(names[p], int(s))] = (y_drug, fac_src)
        for s in slots(p, x_drug):
            dose = ds.plate_dose[p]
            if dose == DOSE_TOP:
                wells[(names[p], int(s))] = (x_drug, fac_top)
            elif dose == DOSE_LOW:
                wells[(names[p], int(s))] = (x_drug, fac_low)
    _STATE.update({
        "wells": wells,
        "truth": {"drug": x_drug, "src": y_drug, "dose_top": DOSE_TOP, "dose_low": DOSE_LOW, "copy_x": COPY_X,
                  "touching": [[names[p], _well_name(int(a)), _well_name(int(b))] for p, a, b in sorted(hit)],
                  "genes_low": [ds.genes[c] for c in low], "fold_low": FOLD_LOW,
                  "genes_up": [ds.genes[c] for c in up], "genes_down": [ds.genes[c] for c in down],
                  "src_fold_up": float(ds.nb_fold[up[0]]) if up else None,
                  "src_fold_down": float(ds.nb_fold[down[0]]) if down else None,
                  "n_plates_touching": n_pl, "expected_dose_k": N_LOW}})


def well(ctx, plate, slot, cells):
    hit = (_STATE.get("wells") or {}).get((str(plate), int(slot)))
    if hit is None or cells.get("drug") != hit[0]:
        return
    fac = hit[1]
    C = cells["counts"]
    r = ctx.rng(int(slot), sum(ord(ch) for ch in str(plate)))
    for c in sorted(fac):
        m = float(fac[c])
        x = C[:, c].astype(np.int64)
        if m < 1.0:
            C[:, c] = r.binomial(x, m).astype(np.float32)
        else:
            C[:, c] = (x + r.poisson(x * (m - 1.0))).astype(np.float32)


def truth(ctx):
    return {"nb_dose_k": dict(_STATE.get("truth") or {})}
