"""Plants of package space (plan/spec/30-space.md 10.2) for the shared fixture of run_tests.py.

The generator already plants what the space checks read: the synthetic gene sets and the OPPOSITE pairs
(HDAC_UP / HDAC_DOWN, COLOC_UP / COLOC_DOWN, COLOC2_UP / COLOC2_DOWN), the NRF2 core (HMOX1 and NRF2_CORE) and its
extension NRF2_EXT, the lineage plant (LINEAGE) and its broad twin (BROAD_TWIN), and the neighbouring-well copy
drug-dose (declared by the tables plug-in as nb_copy). This module re-declares them by name (no hook touches them),
writes their token keys into the truth file (by token id, never by a symbol prefix; TESTS-36) and adds two plants:

    identical_tokens   2 added tokens with the same counts in every cell: binomial(0.8) thinning of the counts of the
                       first gene of HDAC_UP, drawn once per cell and copied to both (one gene_key tie group with
                       reads, in a module)
    balanced_arms      12 added tokens at about 500 CPM of each cell's library; under 3 drugs (every dose, dose
                       scale s of the generator), in each line with a sign e = +1 / -1 drawn once per (drug, line),
                       6 of them are x exp(3 s e) and 6 x exp(-3 s e): a module of 2 x 6 tokens whose sides have
                       equal counts (the arm tie rule: count, then sum, then smallest col)

The 3 drugs are chosen by a fixed rule (no random draw): the generator's inert list (truth method_v3.inert_drugs)
without its first three entries (test_core_rules plants on them) and without the tables plug-in's nb_dose_k pair,
the last three in name order. Only the added tokens' counts are drawn here (this plant's stream), so no count
of a base gene changes.
"""

import sys

import numpy as np

from . import Plant

PLANTS = [
    Plant("identical_tokens", "space", 2200, "expression", "2 tokens, identical counts, thinning 0.8 of 1 gene"),
    Plant("balanced_arms", "space", 2201, "expression", "12 tokens, 3 drugs, 3 doses, fold exp(3 s) up 6, down 6"),
    # declared only (the generator plants them; no hook of this module touches them)
    Plant("space_planted_sets", "space", 2202, "expression", "synthetic gene sets of the generator"),
    Plant("space_opposite_pairs", "space", 2203, "expression", "3 pairs of sets moved oppositely"),
    Plant("space_nrf2", "space", 2204, "expression", "13 + 2 core genes, 25 extension genes"),
    Plant("space_lineage", "space", 2205, "expression", "6 genes in 3 lines, 6 twin genes in every line"),
]
OPPOSITE = (("HDAC_UP", "HDAC_DOWN"), ("COLOC_UP", "COLOC_DOWN"), ("COLOC2_UP", "COLOC2_DOWN"))
THIN = 0.8
N_SIDE = 6
N_DRUGS = 3
BAL_CPM = 500.0
BAL_LN = 3.0
DOSE_SCALE = {0.05: 0.05, 0.5: 0.4, 5.0: 1.0}
VEHICLE_PREFIX = "DMSO"
_STATE = {}


def _gen():
    for m in list(sys.modules.values()):
        if all(hasattr(m, a) for a in ("PLANTED_DRUGS", "RESERVED", "FAILED_DRUG")):
            return m
    return None


def design(ctx):
    ids = ctx.add_tokens(["IDENTICAL_A", "IDENTICAL_B"])
    bal = ctx.add_tokens([f"BALANCED_P{i + 1}" for i in range(N_SIDE)] + [f"BALANCED_M{i + 1}" for i in range(N_SIDE)])
    _STATE["identical"] = ids
    _STATE["plus"], _STATE["minus"] = bal[:N_SIDE], bal[N_SIDE:]
    ds = ctx.design.get("design")
    src = None
    if ds is not None and "HDAC_UP" in getattr(ds, "synth_sets", {}):
        src = list(ctx.genes).index(ds.synth_sets["HDAC_UP"][0])
    _STATE["src"] = src


def _columns(ctx):
    """Positions of this module's tokens in the well hook's `added` array."""
    if "cols" not in _STATE:
        mine = [i for i, o in enumerate(ctx.added_owner) if o == "space"]
        tok = {t: i for i, t in zip(mine, [ctx.added_tokens[i] for i in mine])}
        _STATE["cols"] = {"identical": [tok[t] for t in _STATE["identical"]],
                          "plus": [tok[t] for t in _STATE["plus"]], "minus": [tok[t] for t in _STATE["minus"]]}
    return _STATE["cols"]


def _inert(ds, gen):
    """The generator's inert list (truth method_v3.inert_drugs): no planted effect, no private signature, no role."""
    special = {"Carbamazepine"}
    if gen is not None:
        for a in ("PLANTED_DRUGS", "HDAC", "MTORI", "GLUCO", "STATINS", "CDK46"):
            special |= set(getattr(gen, a, ()) or ())
        special.add(getattr(gen, "FAILED_DRUG", None))
    reserved = set(getattr(gen, "RESERVED", ()) or ()) if gen is not None else set()
    private = set(getattr(ds, "private", {}) or {})
    roles = set(getattr(ds, "role_drugs", ()) or ())
    return [d for d in ds.drugs if d not in special and d not in private and d not in reserved
            and d not in (getattr(ds, "coloc2_x", None), getattr(ds, "coloc2_y", None)) and d not in roles]


def _drugs(ctx):
    """The last N_DRUGS drugs in name order of the generator's inert list without its first three entries
    (test_core_rules plants on them) and without the tables plug-in's nb_dose_k pair."""
    if "drugs" in _STATE:
        return _STATE["drugs"]
    ds = ctx.design.get("design")
    if ds is None:
        _STATE["drugs"] = []
        return _STATE["drugs"]
    inert = _inert(ds, _gen())[3:]
    tb = sys.modules.get(__name__.rsplit(".", 1)[0] + ".tables")
    t = ((getattr(tb, "_STATE", {}) or {}).get("truth") or {}) if tb is not None else {}
    used = {str(t.get("drug", "")), str(t.get("src", ""))}
    free = sorted(str(d) for d in inert if str(d) not in used and not str(d).startswith(VEHICLE_PREFIX))
    _STATE["drugs"] = free[-N_DRUGS:]
    return _STATE["drugs"]


def well(ctx, plate, slot, cells):
    cols = _columns(ctx)
    C, A = cells["counts"], cells["added"]
    r = ctx.rng(int(slot), sum(ord(ch) for ch in str(plate)))
    if _STATE.get("src") is not None:
        x = r.binomial(C[:, _STATE["src"]].astype(np.int64), THIN).astype(np.float32)
        for c in cols["identical"]:
            A[:, c] = x
    lib = C.sum(axis=1).astype(np.float64)
    drugs = _drugs(ctx)
    base = lib * BAL_CPM / 1e6
    e = np.zeros(len(lib))
    if str(cells["drug"]) in drugs:
        s = DOSE_SCALE.get(float(cells["conc"]), 0.0)
        e = BAL_LN * s * _signs(ctx)[drugs.index(str(cells["drug"]))][np.asarray(cells["line"], dtype=np.int64)]
    for c in cols["plus"]:
        A[:, c] = r.poisson(base * np.exp(e)).astype(np.float32)
    for c in cols["minus"]:
        A[:, c] = r.poisson(base * np.exp(-e)).astype(np.float32)


def _signs(ctx):
    """+1 / -1 per (drug, line), drawn once from this plant's stream (part 7): the plus side moves up where the sign
    is +1 and down where it is -1, the minus side the other way, so the pooled response of the drug-dose is about 0
    and no drug-dose-wide pattern of other tokens lines up with the plant."""
    if "signs" not in _STATE:
        _STATE["signs"] = ctx.rng(7).choice(np.array([-1.0, 1.0]), size=(N_DRUGS, len(ctx.lines)))
    return _STATE["signs"]


def truth(ctx):
    ds = ctx.design.get("design")
    tok = {}
    sets = {}
    if ds is not None:
        tok = {str(g): int(t) for g, t in zip(getattr(ds, "out_genes", ds.genes), getattr(ds, "out_tokens", []))}
        for name, syms in sorted((getattr(ds, "synth_sets", {}) or {}).items()):
            sets[name] = sorted(tok[s] for s in syms if s in tok)
        for name, syms in sorted((getattr(ds, "sets", {}) or {}).items()):
            sets.setdefault(name, sorted(tok[s] for s in syms if s in tok))
    core = sorted(set(sets.get("NRF2_CORE", [])) | {tok[s] for s in ("HMOX1", "SLC7A11") if s in tok})
    in_set = set().union(*[set(v) for v in sets.values()]) if sets else set()
    # the generator's filler genes (its SYNTH names) that no set holds: no plant moves them (TESTS-36: the tests read
    # these token keys, never a symbol prefix)
    unplanted = sorted(t for g, t in tok.items() if g.startswith("SYNTH") and t not in in_set)
    return {"identical_tokens": {"tokens": list(_STATE.get("identical", [])), "thinning": THIN,
                                 "source_token": tok.get(str(ds.genes[_STATE["src"]])) if ds is not None and
                                 _STATE.get("src") is not None else None},
            "balanced_arms": {"plus": list(_STATE.get("plus", [])), "minus": list(_STATE.get("minus", [])),
                              "signs": np.asarray(_STATE.get("signs", np.zeros((0, 0)))).astype(int).tolist(),
                              "drugs": list(_STATE.get("drugs", [])), "ln_effect_top_dose": BAL_LN,
                              "cpm": BAL_CPM},
            "set_tokens": sets, "opposite_pairs": [list(p) for p in OPPOSITE],
            "nrf2_core_token": tok.get("HMOX1"), "nrf2_tokens": sorted(set(core) | set(sets.get("NRF2_EXT", []))),
            "lineage_tokens": sets.get("LINEAGE", []), "broad_twin_tokens": sets.get("BROAD_TWIN", []),
            "synth_set_names": sorted((getattr(ds, "synth_sets", {}) or {}).keys()) if ds is not None else [],
            "unplanted_tokens": unplanted}
