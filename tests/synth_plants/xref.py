"""Plants of package xref (plan/spec/50-reference-xref.md 12.3) for the shared fixture of run_tests.py.

    cc_shift        one drug at its three doses: the S-list tokens x 3 at 0.05 uM, the G2M-list tokens x 3 at
                    0.5 uM, both x 3 at 5 uM (the generator's S_PHASE / G2M_PHASE sets, the e1e107c lists); 10
                    follower tokens x 3 per raised list (x 3, x 3, x 9). Truth: dd_cc_module_lfc_abs_gt set at the
                    three drug-doses; cc_slope_s and cc_slope_g2m positive for the followers.
    target_class    three drugs with one moa-fine text get one token's symbol appended to their metadata `targets`
                    (the other targets kept); that token x 8 at their 5 uM wells. Truth: the class (Tahoe, moa-fine,
                    symbol) has the smallest up-test p of the token's up tests.
    bracket_pair    the cc_shift drug and one more drug whose wells and metadata row are labelled
                    '<cc_shift drug> (citrate)' (its biology is kept); at 5 uM the first carries the cc_shift
                    signature (S, G2M list tokens x 3, followers x 9) and the second lowers the same tokens to 1/8
                    of their counts (binomial thinning), so the two signatures are opposite (pooled cosine near -1).
                    Truth (scored only on a run with --with-suite-lists, the flag's source is
                    suite_list:name_rules): dd_pair_same_bracket_base_cos_lt_nsig_ge set on the pair of their 5 uM
                    drug-doses. The pair reuses the cc_shift drug-dose and its tokens, so it adds one active
                    drug-dose and no new responsive token to the shared fixture (review XR-6: the delivered plant
                    raised 130 + 130 other tokens, the embed fit set grew from 955 to 1,060 tokens and two planted
                    checks of space crossed their bounds).

Drugs are chosen by a fixed rule (no random draw): the generator's inert list (truth method_v3.inert_drugs) without
its first three entries (test_core_rules plants on them), without the tables plug-in's nb_dose_k pair and the space
plug-in's balanced_arms drugs, in name order: cc_shift the first; target_class the first three of the largest group
sharing one moa-fine text (not 'unclear'); bracket_pair the cc_shift drug (when its label has no bracket suffix) and
the next remaining drug outside the generator's row-loss and same-plate lists; tokens are SYNTH
fillers that no design list of the generator names, in token order. Counts are edited with draws from this plant's
streams only; truth keys are token ids and (drug label, conc) drug-dose keys.
"""

import re
import sys

import numpy as np

from . import Plant

PLANTS = [
    Plant("cc_shift", "xref", 2400, "expression", "1 drug, 3 doses, S and G2M list tokens x3, 10 followers"),
    Plant("target_class", "xref", 2401, "metadata", "3 drugs, 1 token x8 at 5 uM, targets text of 3 rows"),
    Plant("bracket_pair", "xref", 2402, "metadata", "the cc_shift drug and 1 relabelled drug at 5 uM, its tokens / 8"),
]
CC_FOLD = 3.0
N_FOLLOW = 10
CLASS_FOLD = 8.0
PAIR_FOLD = 8.0
SUFFIX = " (citrate)"
DOSE_TOP = 5.0
BRACKET = re.compile(r"\s*\((?:[^()]|\([^()]*\))*\)\s*$")
_STATE = {}


def _gen():
    for m in list(sys.modules.values()):
        if all(hasattr(m, a) for a in ("PLANTED_DRUGS", "RESERVED", "FAILED_DRUG")):
            return m
    return None


def _peer(name):
    return sys.modules.get(__name__.rsplit(".", 1)[0] + "." + name)


def _inert(ds, gen):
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


def _named(ds):
    """Every string held by the design object in a list, set or dict shorter than half the gene list, one level
    deep (the rule of the core plug-in)."""
    n = len(ds.genes) // 2
    out = set()
    for v in vars(ds).values():
        if isinstance(v, str):
            out.add(v)
        elif isinstance(v, (list, tuple, set)) and len(v) < n:
            out.update(x for x in v if isinstance(x, str))
        elif isinstance(v, dict) and len(v) < n:
            out.update(x for x in v if isinstance(x, str))
            for x in v.values():
                if isinstance(x, str):
                    out.add(x)
                elif isinstance(x, (list, tuple, set)) and len(x) < n:
                    out.update(y for y in x if isinstance(y, str))
    return out


def design(ctx):
    ds = ctx.design.get("design")
    if ds is None or not hasattr(ds, "sets"):
        return
    used = set()
    tb = _peer("tables")
    t = ((getattr(tb, "_STATE", {}) or {}).get("truth") or {}) if tb is not None else {}
    used |= {str(t.get("drug", "")), str(t.get("src", ""))}
    sp = _peer("space")
    if sp is not None and hasattr(sp, "_drugs"):
        used |= set(sp._drugs(ctx))
    free = sorted(str(d) for d in _inert(ds, _gen())[3:] if str(d) not in used and not str(d).startswith("DMSO"))
    _STATE["free"] = free
    named = _named(ds)
    fill = [c for c in range(len(ds.genes)) if str(ds.genes[c]).startswith("SYNTH") and ds.genes[c] not in named]
    need = N_FOLLOW + 1
    if len(free) < 6 or len(fill) < need:
        return
    gi = {g: i for i, g in enumerate(ds.genes)}
    s_cols = [gi[g] for g in ds.sets.get("S_PHASE", []) if g in gi]
    g_cols = [gi[g] for g in ds.sets.get("G2M_PHASE", []) if g in gi]
    follow = fill[:N_FOLLOW]
    cls_col = fill[N_FOLLOW]
    meta = getattr(ds, "drug_meta", {}) or {}
    by_moa = {}
    for d in free[1:]:
        m = str((meta.get(d) or {}).get("moa-fine") or "").strip()
        if m and m.lower() not in ("nan", "unclear"):
            by_moa.setdefault(m, []).append(d)
    groups = sorted((v for v in by_moa.values() if len(v) >= 3), key=lambda v: (-len(v), v))
    if not groups:
        return
    cc_drug = free[0]
    cls_drugs = groups[0][:3]
    rest = [d for d in free[1:] if d not in cls_drugs]
    if len(rest) < 2:
        return
    held = set(getattr(ds, "row_drugs", ()) or ()) | set(getattr(ds, "dup_drugs", ()) or ())
    gen = _gen()
    held |= set(getattr(gen, "TRAILING_SPACE", ()) or ()) if gen is not None else set()
    a_drug = cc_drug if not BRACKET.search(cc_drug) else None
    b_drug = next((d for d in rest if d not in held), None)
    if a_drug is None or b_drug is None:
        return
    b_label = a_drug + SUFFIX
    # the relabel: every well labelled b_drug carries b_label (its biology stays b_drug's), the metadata row too
    for lay in ds.layout:
        for sl, v in list(lay.items()):
            if v[0] == b_drug:
                lay[sl] = (b_label,) + tuple(v[1:])
    meta = getattr(ds, "drug_meta", None)
    for r in getattr(ds, "drug_rows", ()) or ():
        if r.get("drug") == b_drug:
            r["drug"] = b_label
            if isinstance(meta, dict):
                meta[b_label] = r
    tok = [int(x) for x in ctx.token_ids]
    _STATE.update({"cc_drug": cc_drug, "s_cols": s_cols, "g_cols": g_cols, "follow": follow, "cls_drugs": cls_drugs,
                   "cls_col": cls_col, "a_drug": a_drug, "b_drug": b_drug,
                   "b_label": b_label, "tok": tok})


def _scale(C, cols, m, r):
    for c in cols:
        x = C[:, c].astype(np.int64)
        C[:, c] = (x + r.poisson(x * (m - 1.0))).astype(np.float32)


def _thin(C, cols, f, r):
    for c in cols:
        C[:, c] = r.binomial(C[:, c].astype(np.int64), f).astype(np.float32)


def well(ctx, plate, slot, cells):
    if "cc_drug" not in _STATE:
        return
    drug, conc = str(cells.get("drug")), float(cells.get("conc") or 0.0)
    C = cells["counts"]
    r = ctx.rng(int(slot), sum(ord(ch) for ch in str(plate)))
    if drug == _STATE["cc_drug"]:
        raise_s, raise_g = conc in (0.05, DOSE_TOP), conc in (0.5, DOSE_TOP)
        if raise_s:
            _scale(C, _STATE["s_cols"], CC_FOLD, r)
        if raise_g:
            _scale(C, _STATE["g_cols"], CC_FOLD, r)
        k = int(raise_s) + int(raise_g)
        if k:
            _scale(C, _STATE["follow"], CC_FOLD ** k, r)
    elif conc == DOSE_TOP and drug in _STATE["cls_drugs"]:
        _scale(C, [_STATE["cls_col"]], CLASS_FOLD, r)
    elif conc == DOSE_TOP and drug == _STATE["b_label"]:
        _thin(C, _STATE["s_cols"] + _STATE["g_cols"] + _STATE["follow"], 1.0 / PAIR_FOLD, r)


def metadata(ctx, frames):
    if "cc_drug" not in _STATE:
        return
    ds = ctx.design.get("design")
    sym = str(ds.genes[_STATE["cls_col"]])
    dm = frames["drug_metadata"]
    for d in _STATE["cls_drugs"]:
        m = dm["drug"].astype(str) == d
        old = dm.loc[m, "targets"].astype(object)
        dm.loc[m, "targets"] = [sym if x is None or str(x).strip() in ("", "nan") else f"{x}, {sym}" for x in old]


def truth(ctx):
    if "cc_drug" not in _STATE:
        return {}
    ds = ctx.design.get("design")
    tok = _STATE["tok"]
    d = _STATE["cc_drug"]
    res = {"cc_shift": {"drug": d, "fold": CC_FOLD,
                        "drug_doses": [[d, 0.05, "S"], [d, 0.5, "G2M"], [d, DOSE_TOP, "S+G2M"]],
                        "s_tokens": [tok[c] for c in _STATE["s_cols"]],
                        "g2m_tokens": [tok[c] for c in _STATE["g_cols"]],
                        "follower_tokens": [tok[c] for c in _STATE["follow"]],
                        "expected": "dd_cc_module_lfc_abs_gt at the 3 drug-doses; follower slopes S and G2M > 0"},
           "target_class": {"drugs": list(_STATE["cls_drugs"]), "conc": DOSE_TOP, "fold": CLASS_FOLD,
                            "symbol": str(ds.genes[_STATE["cls_col"]]), "token": tok[_STATE["cls_col"]],
                            "moa_fine": str((getattr(ds, "drug_meta", {}).get(_STATE["cls_drugs"][0]) or {}).get(
                                "moa-fine") or ""),
                            "expected": "the Tahoe class of this symbol: smallest up-test p of the token"}}
    if _STATE.get("b_label"):
        res["bracket_pair"] = {"drugs": [_STATE["a_drug"], _STATE["b_label"]], "conc": DOSE_TOP, "fold": PAIR_FOLD,
                               "tokens_a": [tok[c] for c in _STATE["s_cols"] + _STATE["g_cols"] + _STATE["follow"]],
                               "tokens_b": [tok[c] for c in _STATE["s_cols"] + _STATE["g_cols"] + _STATE["follow"]],
                               "direction_b": "down",
                               "relabelled_from_inert_drug": _STATE["b_drug"],
                               "expected": "dd_pair_same_bracket_base_cos_lt_nsig_ge on the 5 uM pair (with "
                                           "--with-suite-lists)"}
    return res
