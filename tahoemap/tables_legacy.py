"""tables_legacy - the e1e107c implementations of the names tahoemap.tables served before its conversion (20-tables
6.1). Legacy module (no CONTRACT): tahoemap.tables serves these names through its module __getattr__ and
tables.DEPRECATED, and tables._legacy_units builds the legacy units of the tables files with them, until
plan/requests/tables--final.md deletes this module. Changes against e1e107c: the inputs of 20-tables 6.3 (the neighbour
tier is the registry id of the main pair flag, NB_TOKEN maps those ids; no cell-cycle share; no translation-inhibitor
token), DOCS built from the tables FileSpecs, gene_flags / NOISE_RNA_RE / PLATE_SCALE_FLAG copied from e1e107c
atlas_core, mechanisms imported inside the functions that read it, and gene_flag_inputs computed by the same inner
function (flag_input_cols) that tables._legacy_units uses."""

import json
import math
import os
import re
import time
import warnings

import numpy as np
import pandas as pd
import pyarrow as pa
import scipy.sparse as sp

from . import atlas_core as A
from . import tlib as T
from .common import (ARTIFACT_FLAGS, FLAG_TEXT, NB_CLEARED, NB_FLAG, NB_TOP, TL_DD, TL_RISE, has_artifact, log,
                     read_effects_index, read_stamp, replace_file, write_json, write_parquet)
from .tensor import AMB_FRAC, measured_mask

# copied from e1e107c atlas_core (the converted core serves them only until tables lands)
PLATE_SCALE_FLAG = 1.2
NOISE_RNA_RE = re.compile(r"^(7SK|RN7SK|RNU|SNOR|SCARNA|MT-|MTND|MTCO|MTATP|MTCY|RP[LS]\d+[A-Z]*P\d|H1-\d|H[2-4]C\d|"
                          r"H2[AB]C\d|ENSG)")
TOKENS_A = ARTIFACT_FLAGS           # the e1e107c token list of the legacy 'clean' units (schema definitions)
VERSION = 8


def _mechanisms():
    from . import mechanisms
    return mechanisms


def gene_flags(base, posunc=False, poseff=0.0, notcorr=False, pscale=1.0):
    """e1e107c atlas_core.gene_flags (its texts are its own)."""
    f = [x for x in str(base or "").split("; ") if x]
    if np.isfinite(pscale) and pscale > PLATE_SCALE_FLAG and "noisy plate (z scaled)" not in f:
        nxt = [i for i, x in enumerate(f) if x in ("unreliable plate only", "position not correctable",
                                                     "wells disagree")]
        f.insert(nxt[0] if nxt else len(f), "noisy plate (z scaled)")
    if notcorr and "position not correctable" not in f:
        f.append("position not correctable")
    if posunc:
        f.append("position correction uncertain")
    if np.isfinite(poseff) and abs(poseff) > 0.2:
        f.append("position effect removed")
    return "; ".join(f)


VERSION_E1 = 7                         # 3: a cell-cycle shift blocks a gene only when it explains its change;
#                                     4: each cell-cycle-flagged drug-dose is judged with slopes fitted without it;
#                                     5: neighbouring wells; flags of record; translation-inhibitor caveat;
#                                        annotations; drug_line_response; lfc_vs_dmso; n_wells; dose_plates;
#                                        TP53 'not recorded'
#                                     6: per-line cells (drug_line_top, line_effects best_*) read the translation-
#                                        inhibitor token from their own per-line sign, not the pooled one; line_effects
#                                        best_up_flags / best_down_flags (the clean best's caveats); neighbouring
#                                        wells: tier 'dose response' and the chance rate in the top-dose alert
#                                     7: drugdoses.parquet chembl_mechanisms and annotation_alert (from drugs.parquet,
#                                        by drug)
DD_FROM_DRUGS = ("chembl_mechanisms", "annotation_alert")   # drugs.parquet columns copied onto each drug-dose

LFC_MIN = A.LFC_MIN                 # log2(1.2): smallest change the atlas counts
Q_CUT = A.Q_CUT                     # 0.10: the atlas FDR cut
KEEP_Z = 3.0                        # drug_effects keeps |pooled z| >= this, or q_up / q_down < Q_CUT
LINE_Z = 2.0                        # drug_effects (descriptive): a line is 'up' at per-line z >= 2 and lfc >= log2 1.2
LINE_Z_FLOOR = 4.0                  # per-line significance: the calibrated |z| cut t is never below this
LINE_CHANCE_MAX = 0.05              # t: expected chance passes per (gene, line) over the clean drug-doses <= this
NULL_POOLED_Z = 2.0                 # calibration null: (gene, clean drug-dose) pairs with pooled |z| < this
CAL_MAX_GENES = 3000                # calibration: at most this many genes (evenly spaced cols)
CAL_STEP = 0.05                     # calibration: grid of candidate cuts (and histogram bin width)
CAL_Z_MAX = 50.0                    # calibration: the grid ends here (|z| above it share the last bin)
STRONG_LFC = math.log2(1.5)         # line_effects counts: fold >= 1.5 (or <= 1/1.5)
DEPLETE_Z = -3.0                    # lines.n_dd_depleted: relative-abundance z (DD_Az) <= this
ABUNDANCE_UNTRUSTED = ("unreliable plate only", "position not correctable", "wells disagree")   # flags that make a
                                    # drug-dose's cell counts untrustworthy (toxic etc. are what depletion means)
MIN_SD_DD = 10                      # response_sd needs >= this many measured clean drug-doses
CC_FLAG = "cell-cycle shift"        # the drug-dose flag (atlas_core.flags_for) that cell_cycle_share() refines per gene
CC_CLEARED = "cell-cycle shift (explains ~{pct}% here)"   # its gene-level text where the shift is not the explanation
                                    # of the gene's change: no artifact flag (pct = round(100 x share))
CC_SAFETY = 2.0                     # the fitted slopes are doubled before the rule (noise attenuates fitted slopes)
CC_SHARE_MAX = 0.5                  # not the explanation: CC_SAFETY x share < this and the change left after the
                                    # doubled prediction, |lfc| x (1 - CC_SAFETY x share), >= log2 1.2
CC_HUBER = 2.5                      # cell-cycle slopes: Huber weights beyond this many robust SDs of the residuals
CC_MIN_FIT = 20                     # cell-cycle slopes need >= this many fitted drug-doses (per gene: finite lfc)
CC_MODULES = ("S_PHASE", "G2M_PHASE")   # the atlas modules whose pooled lfc (drugdose.csv <module>_lfc) the slopes use
MAX_LINES_LISTED = 12               # lines_up / lines_down: at most this many names
TOP_CELLS = 15                      # drug_line_top: (drug-dose, line) cells per gene and direction
TOP_GENES = 15                      # drugdoses top_up / top_down
MIN_ACTIVE_GENES = 10               # lowest_active_dose: significant genes a dose needs to count as active
RESPONSIVE_MIN_DD = 3               # signature_r_between_doses: genes significant in >= this many drug-doses
PATTERNS = ("none", "single dose", "all doses, stronger at high dose", "all doses, flat", "top dose only",
            "rises with dose", "two highest doses", "inconsistent across doses")   # atlas_core.dose_shape outcomes
_PAT = np.array(PATTERNS, dtype=object)

# Neighbouring wells (neighbour_wells; README 'Neighbouring wells'). A drug-dose whose signature is mostly that of a
# well right next to it on the same plate (another compound) may carry that well's signal.
NB_MIN_SIG = 30                     # a judged drug-dose needs >= this many significant genes (noise RNAs left out);
#                                     below this the hits were weak drug-doses next to neighbours with > 1,800 genes
NB_Z = 3.0                          # 'moves a gene the same way': pooled |z| >= this, with the same sign
NB_SHARE = 0.5                      # J: share of its significant genes the neighbour moves the same way, >= this
NB_TOPK = 30                        # the neighbour's strongest significant genes (largest |z|) ...
NB_TOP_SHARE = 0.3                  # ... of which the judged drug-dose moves >= this share the same way (T)
NB_MIN_SHARED = 10                  # and >= this many shared genes
NB_OTHER = 0.2                      # its other doses move < this share of the shared genes (the gap 0.13 -> 0.39
#                                     between carry-over and true class neighbours on the real data)
NB_GENE_Z = 2.0                     # per gene: the token holds where a partner moves the gene the same way at |z| >=
NB_DOSE_TOPK = 10                   # at a top dose: the judged drug-dose's strongest shared genes (largest |z|) ...
NB_DOSE_MIN = 3                     # ... of which >= this many move the same way at |z| >= NB_Z at one of its lower
#                                     doses: a dose response of the drug's own effect (tier 'dose response', no token).
#                                     Version 5 had no such tier: RMC-6236 5 uM (next to Trametinib 5 uM) carried the
#                                     top-dose caveat on 498 genes although ETV5, SPRY4 and EGR1 already fell at 0.5 uM
NB_TIERS = ("artifact", "top dose", "same mechanism", "dose response")   # strongest first; the first two carry a
#                                     token
NB_TOKEN = {"nb_touching_higher_doses_below": NB_FLAG, "nb_touching_no_higher_dose_lower_below": NB_TOP}
#                                     registry ids of the main pair flag (20-tables 6.3)
NB_ORIENT = ("side by side", "above/below", "diagonal", "two apart", "3+ apart")
WELL_ROWS = "ABCDEFGH"
# drug_line_response.parquet: how strongly each line responds to each drug-dose, and in which lines it is selective
SEL_Z = 3.0                         # selective: sel_z >= this ...
SEL_MIN_GENES = 20                  # ... and n_genes >= this
SEL_MAD_FLOOR = 0.25                # sel_z divides by max(1.4826 x MAD over the drug-dose's lines, this)
RMS_CLIP = 10.0                     # rms_z clips each per-line z at +-this
T_UNREL = "unreliable plate only"   # the atlas flag of a drug-dose whose every well is on an unreliable plate
UM = "µM"


# ----------------------------------------------------------------------------- vectorised atlas rules
def dose_shape_codes(V, thr=2.0):
    """atlas_core.dose_shape for many rows at once. V = rows x doses (ascending conc, signed so that positive = the
    effect; NaN = no value at that dose) -> int8 codes into PATTERNS. Same rules in the same order: NaNs are dropped
    first (the remaining doses keep their order), then none / single dose / all doses (stronger or flat) / top dose
    only / rises with dose / two highest doses / inconsistent."""
    V = np.asarray(V, dtype=np.float64)
    if V.ndim == 1:
        V = V[:, None]
    nr, m = V.shape
    fin = np.isfinite(V)
    n = fin.sum(axis=1)
    C = np.take_along_axis(V, np.argsort(~fin, axis=1, kind="stable"), axis=1)   # finite values first, in order
    pos = np.arange(m)[None, :]
    r = np.arange(nr)
    first = C[:, 0]
    last = C[r, np.maximum(n - 1, 0)]
    sec = C[r, np.maximum(n - 2, 0)]
    mx = np.max(np.where(pos < n[:, None], C, -np.inf), axis=1)
    mn = np.min(np.where(pos < n[:, None], C, np.inf), axis=1)
    mx_prev = np.max(np.where(pos < (n - 1)[:, None], C, -np.inf), axis=1)
    if m > 1:
        mono = ((C[:, 1:] >= C[:, :-1] - 0.5) | ~(pos[:, 1:] < n[:, None])).all(axis=1)
    else:
        mono = np.ones(nr, dtype=bool)
    top = last >= thr
    conds = [(n == 0) | (mx < thr), n == 1, (mn >= thr) & (last - first >= 1.0), mn >= thr,
             top & (mx_prev < thr * 0.75), top & mono, (n >= 3) & (np.minimum(sec, last) >= thr)]
    return np.select(conds, list(range(7)), 7).astype(np.int8)


def flag_strings(base, d, posunc, poseff, pscale, cc_pct=None, nb=None, rise=None):
    """Per (drug-dose d, gene) item: atlas_core.gene_flags(base[d], posunc, poseff, pscale=pscale) and whether it is
    clean (no artifact flag: common.has_artifact). base = the drug-doses' flags of record (dd_flags_of_record).
    Then three per-gene readings of drug-dose tokens, in this order:
    cc_pct (int per item; -1 = no change): where the drug-dose's 'cell-cycle shift' is not the explanation of this
        gene's change (cell_cycle_share), the percentage of the change it explains; the token then reads CC_CLEARED,
        which is no artifact flag.
    nb (bool per item, or None = no per-gene reading): where False, the neighbouring-well tokens (NB_FLAG and NB_TOP)
        read NB_CLEARED: no partner moves this gene the same way (nb_gene_mask), so this value is not under that
        suspicion.
    rise (bool per item, or None): the translation-inhibitor token TL_DD reads TL_RISE where True (the gene rises:
        DD_lfc > 0) and is dropped where False.
    gene_flags only thresholds its inputs, so each distinct (d, cc_pct, noisy, uncertain, removed, nb, rise)
    combination is formatted once."""
    d = np.asarray(d, dtype=np.int64)
    if d.size == 0:
        return np.array([], dtype=object), np.array([], dtype=bool)
    posunc = np.asarray(posunc, dtype=bool)
    poseff = np.asarray(poseff, dtype=np.float64)
    pscale = np.asarray(pscale, dtype=np.float64)
    pct = np.full(d.size, -1, dtype=np.int64) if cc_pct is None else np.clip(np.asarray(cc_pct, np.int64), -1, 100)
    # 0 = no per-gene reading, 1 = False, 2 = True
    nbv = np.zeros(d.size, np.int64) if nb is None else np.asarray(nb, dtype=bool).astype(np.int64) + 1
    rsv = np.zeros(d.size, np.int64) if rise is None else np.asarray(rise, dtype=bool).astype(np.int64) + 1
    noisy = np.isfinite(pscale) & (pscale > PLATE_SCALE_FLAG)
    moved = np.isfinite(poseff) & (np.abs(poseff) > 0.2)
    key = ((((d * 102 + pct + 1) * 8 + noisy * 4 + posunc * 2 + moved) * 3 + nbv) * 3 + rsv)
    _, first, inv = np.unique(key, return_index=True, return_inverse=True)
    strs = []
    for i in first:
        f = gene_flags(base[d[i]], bool(posunc[i]), float(poseff[i]), pscale=float(pscale[i]))
        if f:
            toks = f.split("; ")
            if pct[i] >= 0:
                toks = [CC_CLEARED.format(pct=int(pct[i])) if x == CC_FLAG else x for x in toks]
            if nbv[i] == 1:
                toks = [NB_CLEARED if x in (NB_FLAG, NB_TOP) else x for x in toks]
            if rsv[i] == 2:
                toks = [TL_RISE if x == TL_DD else x for x in toks]
            elif rsv[i] == 1:
                toks = [x for x in toks if x != TL_DD]
            f = "; ".join(toks)
        strs.append(f)
    clean = np.array([not has_artifact(s) for s in strs], dtype=bool)
    return np.array(strs, dtype=object)[inv.ravel()], clean[inv.ravel()]


def cc_cleared(lfc, share, safety=CC_SAFETY):
    """The cell-cycle rule (module docstring, 'Cell-cycle shift'): the shift is not the explanation of a change lfc
    of which it would explain `share` when safety x share < CC_SHARE_MAX and the change left after the safety-scaled
    prediction, |lfc| x (1 - safety x share), is at least the 1.2x floor. NaN share -> False (the flag stays)."""
    lfc = np.abs(np.asarray(lfc, dtype=np.float64))
    share = np.asarray(share, dtype=np.float64)
    with np.errstate(invalid="ignore"):
        return np.isfinite(share) & (safety * share < CC_SHARE_MAX) & (lfc * (1.0 - safety * share) >= LFC_MIN)


def cc_rule(lfc, pred, safety=CC_SAFETY):
    """For (drug-dose, gene) items whose drug-dose carries 'cell-cycle shift': lfc = the gene's pooled log2 fold
    change there, pred = the part of it the shift predicts (bS x S + bG x G, the gene's fitted slopes times the
    drug-dose's S / G2M module lfc). Returns (share, cleared): share = |pred| / |lfc| when pred has the sign of lfc,
    else 0, capped at 1 (NaN when either is missing); cleared = cc_cleared(lfc, share, safety)."""
    lfc = np.asarray(lfc, dtype=np.float64)
    pred = np.asarray(pred, dtype=np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        same = (np.sign(pred) == np.sign(lfc)) & (lfc != 0)
        share = np.where(same, np.minimum(np.abs(pred) / np.where(lfc != 0, np.abs(lfc), 1.0), 1.0), 0.0)
    share = np.where(np.isfinite(lfc) & np.isfinite(pred), share, np.nan)
    return share, cc_cleared(lfc, share, safety)


def cell_cycle_share(lfc, s_lfc, g_lfc, dd_flags, posunc=None, chunk=4096):
    """How much of a gene's change at a drug-dose flagged 'cell-cycle shift' the shift itself would explain.

    The flag is a property of the drug-dose: its cells moved into or out of S or G2/M (the S_PHASE / G2M_PHASE
    modules' pooled lfc moved). A gene's change there may then only reflect the new mix of cell-cycle phases - for a
    gene that goes with the cell cycle. How much a gene goes with it is measured on the data: per gene, a robust
    regression (OLS, then one Huber reweighting at CC_HUBER robust SDs of the residuals) of its pooled lfc on the two
    modules' pooled lfc, lfc ~ a + bS x S + bG x G, over the drug-doses without any other artifact flag (none, or
    only the cell-cycle shift; per gene also without 'position correction uncertain'). At every drug-dose whose flags
    include 'cell-cycle shift' the shift predicts pred = bS x S + bG x G of the change (cc_rule gives the share and
    whether it is cleared), with the slopes fitted without that drug-dose when it is in the fit (leave-one-out: a
    rank-1 downdate of the final weighted fit, the Huber weights kept): the flagged drug-doses have the largest |S|
    and |G|, so a strong change of the gene's own there would otherwise pull the slopes toward explaining it. Slopes
    need >= CC_MIN_FIT fitted drug-doses with a value for the gene (also after leaving one out). The slopes returned
    (bS, bG: genes.parquet cc_slope_*) are those of the full fit.
    Returns cc (bool per drug-dose: its flags include 'cell-cycle shift'), share (drug-doses x genes float32; NaN
    outside the cc rows or without slopes), cleared (drug-doses x genes bool), the slopes bS, bG (float32 per gene,
    NaN without a fit) and the number of drug-doses in the fit."""
    Dn, gK = lfc.shape
    toks = [set(str(f or "").split("; ")) for f in dd_flags]
    cc = np.array([CC_FLAG in t for t in toks], dtype=bool)
    S = np.asarray(s_lfc, dtype=np.float64)
    G = np.asarray(g_lfc, dtype=np.float64)
    fit = np.array([(t & set(ARTIFACT_FLAGS)) <= {CC_FLAG} for t in toks], dtype=bool) & np.isfinite(S) \
        & np.isfinite(G)
    share = np.full((Dn, gK), np.nan, dtype=np.float32)
    cleared = np.zeros((Dn, gK), dtype=bool)
    bS = np.full(gK, np.nan, dtype=np.float32)
    bG = np.full(gK, np.nan, dtype=np.float32)
    nf = int(fit.sum())
    if nf < CC_MIN_FIT or not cc.any():
        return cc, share, cleared, bS, bG, nf
    fi = np.flatnonzero(fit)
    pos_fit = {int(d): k for k, d in enumerate(fi)}                          # drug-dose -> its row in the fit
    rows = np.flatnonzero(cc & np.isfinite(S) & np.isfinite(G))
    X = np.column_stack([np.ones(nf), S[fi], G[fi]])                         # n x 3
    XX = (X[:, :, None] * X[:, None, :]).reshape(nf, 9)                       # n x 9: the products x_i x_j
    for g0 in range(0, gK, chunk):
        g1 = min(gK, g0 + chunk)
        Y = np.asarray(lfc[fi, g0:g1], dtype=np.float64)                      # n x c
        ok = np.isfinite(Y)
        if posunc is not None:
            ok &= ~np.asarray(posunc[fi, g0:g1], dtype=bool)
        n_ok = ok.sum(axis=0)
        enough = n_ok >= CC_MIN_FIT
        W = ok.astype(np.float64)
        Y = np.where(ok, Y, 0.0)
        for it in range(2):                                                   # OLS, then one Huber reweighting
            A_ = (W.T @ XX).reshape(-1, 3, 3) + np.eye(3)[None] * 1e-9          # c x 3 x 3: X' W X per gene
            rhs = (W * Y).T @ X                                                # c x 3: X' W y per gene
            B = np.linalg.solve(A_, rhs[..., None])[..., 0]                   # c x 3
            if it:
                break
            R = Y - X @ B.T
            with np.errstate(all="ignore"):
                sc = 1.4826 * np.nanmedian(np.where(ok, np.abs(R), np.nan), axis=0)
                sc = np.where(np.isfinite(sc) & (sc > 0), sc, 1.0)
                W = ok * np.minimum(1.0, CC_HUBER * sc[None, :] / np.maximum(np.abs(R), 1e-12))
        B[~enough] = np.nan
        bS[g0:g1], bG[g0:g1] = B[:, 1], B[:, 2]
        if rows.size:
            pred = S[rows, None] * B[None, :, 1] + G[rows, None] * B[None, :, 2]
            # leave-one-out: a judged drug-dose that is itself in the fit (its only artifact flag is the shift) is
            # judged with the slopes fitted without it (a rank-1 downdate of X'WX and X'Wy, with the Huber weights
            # of the full fit), so a strong change of its own does not pull the slopes toward explaining it
            for ri, d_ in enumerate(rows):
                k = pos_fit.get(int(d_))
                if k is None:
                    continue
                w = W[k]                                                       # c: this row's weight per gene
                if not (w > 0).any():
                    continue
                A1 = A_ - w[:, None, None] * XX[k].reshape(1, 3, 3)
                r1 = rhs - (w * Y[k])[:, None] * X[k][None, :]
                with np.errstate(all="ignore"):
                    B1 = np.linalg.solve(A1, r1[..., None])[..., 0]
                p1 = S[d_] * B1[:, 1] + G[d_] * B1[:, 2]
                p1[(n_ok - ok[k]) < CC_MIN_FIT] = np.nan
                pred[ri] = np.where(w > 0, p1, pred[ri])
            sh, cl = cc_rule(lfc[rows, g0:g1], pred)
            share[rows, g0:g1] = sh
            cleared[rows, g0:g1] = cl
    return cc, share, cleared, bS, bG, nf


# ----------------------------------------------------------------------------- neighbouring wells
def _as_bool(s):
    """A table column as a bool array (True / 'True' / 1 -> True)."""
    s = pd.Series(s)
    if s.dtype == bool:
        return s.to_numpy()
    return s.astype(str).str.strip().str.lower().isin(["true", "1", "1.0"]).to_numpy()


def well_rc(well):
    """(row, column) of a well name, 0-based: 'F1' -> (5, 0); (-1, -1) when it is not a plate well."""
    w = str(well or "").strip()
    if len(w) < 2 or w[0].upper() not in WELL_ROWS or not w[1:].isdigit():
        return -1, -1
    return WELL_ROWS.index(w[0].upper()), int(w[1:]) - 1


def _orient(dr, dc):
    """NB_ORIENT index of two wells dr rows and dc columns apart."""
    m = max(dr, dc)
    if m >= 3:
        return 4
    if m == 2:
        return 3
    return 0 if dr == 0 else (1 if dc == 0 else 2)


def well_pairs(wells, salt, plate_order=None):
    """Ordered pairs (a, b) of drug-doses whose wells sit on the same plate. Wells: not DMSO, used in their drug-dose
    (drugdose_row >= 0), not on an unreliable plate; a and b of different compounds (salt[a] != salt[b], salt =
    the salt_base per drug-dose). Per pair the closest placement over the plates they share: cheb (Chebyshev
    distance; 1 = touching: side by side, above/below or at a corner), orient (index into NB_ORIENT) and places: every
    touching placement as 'plate10 F1 next to G1' (a's well first; plates in plate_order, then by name).
    Returns a DataFrame with a, b, cheb, orient, places (list of str), plates (list of str)."""
    w = wells
    ok = ~_as_bool(w["is_dmso"]) & _as_bool(w["used_in_drugdose"]) & (pd.to_numeric(
        w["drugdose_row"], errors="coerce").fillna(-1).to_numpy(np.int64) >= 0)
    if "unreliable_plate" in w:
        ok &= ~_as_bool(w["unreliable_plate"])
    w = w[ok]
    rc = np.array([well_rc(x) for x in w["well"].astype(str)], dtype=np.int64).reshape(-1, 2)
    keep = rc[:, 0] >= 0
    w, rc = w[keep], rc[keep]
    d = w["drugdose_row"].to_numpy(dtype=np.int64)
    pl = w["plate"].astype(str).to_numpy()
    wl = w["well"].astype(str).to_numpy()
    order = {p: i for i, p in enumerate(plate_order or [])}
    plates = sorted(set(pl), key=lambda p: (order.get(p, len(order)), len(p), p))
    parts = []
    for pi, p in enumerate(plates):
        i = np.flatnonzero(pl == p)
        if i.size < 2:
            continue
        x, y = np.meshgrid(i, i, indexing="ij")
        x, y = x.ravel(), y.ravel()
        m = (d[x] != d[y]) & (np.asarray(salt, dtype=object)[d[x]] != np.asarray(salt, dtype=object)[d[y]])
        x, y = x[m], y[m]
        dr = np.abs(rc[x, 0] - rc[y, 0])
        dc = np.abs(rc[x, 1] - rc[y, 1])
        parts.append(pd.DataFrame({"a": d[x], "b": d[y], "cheb": np.maximum(dr, dc),
                                   "orient": [_orient(u, v) for u, v in zip(dr, dc)], "pi": pi,
                                   "place": [f"{p} {wl[u]} next to {wl[v]}" for u, v in zip(x, y)], "plate": p}))
    if not parts:
        return pd.DataFrame({"a": np.zeros(0, np.int64), "b": np.zeros(0, np.int64), "cheb": np.zeros(0, np.int64),
                             "orient": np.zeros(0, np.int64), "places": [], "plates": []})
    F = pd.concat(parts, ignore_index=True)
    F = F.sort_values(["a", "b", "cheb", "orient", "pi"], kind="stable")
    touch = F[F["cheb"] == 1]
    places = touch.groupby(["a", "b"], sort=False)["place"].agg(list)
    tplates = touch.groupby(["a", "b"], sort=False)["plate"].agg(lambda s: list(dict.fromkeys(s)))
    P = F.drop_duplicates(["a", "b"], keep="first")[["a", "b", "cheb", "orient"]].reset_index(drop=True)
    key = list(zip(P["a"], P["b"]))
    P["places"] = [places.get(k, []) for k in key]
    P["plates"] = [tplates.get(k, []) for k in key]
    return P


def _target_set(t):
    return {x.strip().upper() for x in str(t or "").replace(";", ",").split(",")
            if x.strip() and x.strip().upper() not in ("NAN", "NONE", "-")}


def same_mechanism(a, b, moa, targets, drug, classes=None):
    """(what, source) when drug-doses a and b share an annotated mechanism, else None: Tahoe moa_fine (not '' or
    'unclear'), Tahoe targets (a target in common), or a mechanism class (classes = {drug: [class keys]},
    mechanisms.classes_by_drug). Checked in that order; the first match is named with its source."""
    ma, mb = str(moa[a] or "").strip(), str(moa[b] or "").strip()
    if ma and ma.lower() not in ("unclear", "nan", "none") and ma.lower() == mb.lower():
        return ma, "Tahoe moa_fine"
    common = sorted(_target_set(targets[a]) & _target_set(targets[b]))
    if common:
        return ", ".join(common), "Tahoe targets"
    if classes:
        cb = set(classes.get(str(drug[b]), []))
        common = [k for k in classes.get(str(drug[a]), []) if k in cb]
        if common:
            return ("; ".join(_mechanisms().class_info(k).get("label", k) for k in common),
                    "drug class, tahoemap/data/drug_classes.json")
    return None


def parse_partners(partners, n=None):
    """{drug-dose: [partner drug-doses]} from a mapping, a sequence of lists, or the ','-joined text of
    drugdoses.parquet nb_partners (one entry per drug-dose; '' = none)."""
    if isinstance(partners, dict):
        items = partners.items()
    else:
        items = enumerate(partners)
    out = {}
    for d, ps in items:
        if ps is None or (isinstance(ps, float) and not np.isfinite(ps)):
            continue
        if isinstance(ps, str):
            ps = [int(x) for x in ps.split(",") if x.strip().lstrip("-").isdigit()]
        ps = [int(p) for p in ps if int(p) >= 0 and (n is None or int(p) < n)]
        if ps:
            out[int(d)] = ps
    return out


def nb_gene_mask(z, partners, gene_z=NB_GENE_Z):
    """The genes that carry a drug-dose's neighbouring-well token: gene g of drug-dose d (with partners) is marked
    when sign(z[d, g]) != 0 and some partner p has the same sign with |z[p, g]| >= gene_z. z = pooled z (drug-doses x
    genes; any subset of gene columns, e.g. one gene's column); partners: see parse_partners. Returns a bool array of
    z's shape (False for drug-doses without partners)."""
    z = np.asarray(z)
    mask = np.zeros(z.shape, dtype=bool)
    for d, ps in parse_partners(partners, z.shape[0]).items():
        sd = np.sign(np.nan_to_num(np.asarray(z[d], dtype=np.float64)))
        hit = np.zeros(z.shape[1:], dtype=bool)
        for p in ps:
            zp = np.nan_to_num(np.asarray(z[p], dtype=np.float64))
            hit |= (np.sign(zp) == sd) & (np.abs(zp) >= gene_z)
        mask[d] = hit & (sd != 0)
    return mask


def _pct(x):
    return f"{int(round(100.0 * float(x)))}"


def _dose_list(doses):
    """'0.5 and 5 µM' ('' for none)."""
    return _and(doses) + " " + UM if len(doses) else ""


def _and(xs):
    """'a', 'a and b', 'a, b and c' ('' for none)."""
    xs = [str(x) for x in xs]
    if len(xs) <= 1:
        return "".join(xs)
    return ", ".join(xs[:-1]) + " and " + xs[-1]


def _chance_text(chance):
    """' Pairs 3 or more wells apart pass this test too: ...' for a top-dose alert ('' without far pairs). chance =
    (expected passes from the far pairs, touching pairs passing at this tier, far pairs judged)."""
    if not chance or chance[0] is None or not chance[2]:
        return ""
    exp, n_pass, _n_far = chance
    share = f" (about {_pct(exp / n_pass)}%)" if n_pass else ""
    return (f" Pairs 3 or more wells apart pass this test too: at their rate, about {exp:.1f} of the {n_pass} "
            f"touching pairs that pass at a top dose are expected by chance{share}.")


def nb_alert(rec):
    """The plain-words alert of one drug-dose's neighbouring-well record (neighbour_wells' per-tier templates; % rounded
    to integers). rec: tier, role ('judged': the weaker drug-dose of the pair, 'partner': the stronger one, which
    gets the tier only when its own other doses do not show the shared genes either), k, n, n_b, where, plates,
    partner, other, own, doses (the other doses compared), top (this is the drug's top dose), has_other (it has other
    doses to compare), mech ((what, source) or None), g (genes carrying the token), dose_k and dose_at (tier 'dose
    response': how many of its NB_DOSE_TOPK strongest shared genes its lower dose dose_at moves the same way), chance
    ((expected passes from the far pairs, touching pairs passing, far pairs judged) of its tier: the top-dose alert
    states it)."""
    k, n, partner = rec["k"], rec["n"], rec["partner"]
    places = rec.get("places") or [p for p in str(rec["where"]).split("; ") if p]
    head = (f"{k} of its {n} significant genes move the same way in the neighbouring well"
            f"{'s' if len(places) > 1 else ''} {_and(places)}")
    tier, role = rec["tier"], rec["role"]
    if tier == "artifact":
        if role == "judged" and rec["own"] >= NB_OTHER:
            return (f"{head} ({partner}, {rec['n_b']} significant genes), which shows them at its other doses too "
                    f"({_pct(rec['own'])}%). This drug's higher doses ({_dose_list(rec['doses'])}) move "
                    f"{_pct(rec['other'])}% of them. The signal probably came from the neighbouring well. Flagged on "
                    f"{rec['g']} genes: those the neighbour moves the same way.")
        return (f"{head} ({partner}), and neither compound moves them at its other doses ({_pct(rec['other'])}% and "
                f"{_pct(rec['own'])}%). Probably a local problem on this part of {_and(rec['plates'])}. Flagged on "
                f"{rec['g']} genes.")
    if tier == "top dose":
        ch = _chance_text(rec.get("chance"))
        if role == "judged":
            low = (f"and its lower doses move {_pct(rec['other'])}% of them" if rec["has_other"]
                   else "and it has no lower dose to compare")
            return (f"This is the drug's top dose. {head} ({partner}), {low}. The data cannot tell a carried-over "
                    f"signal from a real effect: shown with this alert, not flagged.{ch}")
        return (f"{head} ({partner}, at that drug's top dose), and neither compound moves them at its other doses "
                f"({_pct(rec['other'])}% and {_pct(rec['own'])}%). The data cannot tell a carried-over signal from a "
                f"real effect: shown with this alert, not flagged.{ch}")
    if tier == "dose response":
        return (f"This is the drug's top dose. {head} ({partner}), and its lower doses move {_pct(rec['other'])}% "
                f"of them. But its {rec['dose_at']} {UM} dose already moves {rec['dose_k']} of its "
                f"{NB_DOSE_TOPK} strongest shared genes the same way (|z| >= {NB_Z:g}): the drug's own effect grows "
                "with the dose. Probably a real effect, not a carried-over signal. Not flagged.")
    what, src = rec["mech"] or ("", "")
    pre = "This is the drug's top dose. " if rec["top"] else ""
    return (f"{pre}{head} ({partner}), which has the same annotated mechanism ({what}, {src}): probably a real class "
            "effect. Not flagged.")


def neighbour_wells(wells, dd, sig, z, classes=None, plate_order=None, gene_z=NB_GENE_Z):
    """The neighbouring-well rule (README 'Neighbouring wells'): is a drug-dose's signature mostly that of a well right
    next to it on the same plate (another compound), which its own other doses do not show?

    a. Wells (well_pairs): not DMSO, used in their drug-dose, not on an unreliable plate. Ordered pairs (a, b) of
       drug-doses of different compounds with wells on the same plate at Chebyshev distance 1 (side by side,
       above/below, corner); the place text is kept per plate ('plate10 F1 next to G1').
    b. sig = +1 / -1 / 0: the atlas significance call (noise RNAs 0); s3 = sign(z) where |z| >= NB_Z; nsig = the
       significant genes; top_b = b's NB_TOPK significant genes with the largest |z| (stable sort).
    c. (a, b) is judged when nsig[a] >= NB_MIN_SIG, nsig[b] >= nsig[a] and len(top_b) >= 10. shared = a's
       significant genes that b moves the same way (s3[b] == sig[a]); J = |shared| / nsig[a]; T = the share of top_b
       that a moves the same way. It resembles b when |shared| >= NB_MIN_SHARED, J >= NB_SHARE, T >= NB_TOP_SHARE.
    d. Other doses = the same drug name at another concentration, leaving out drug-doses flagged 'unreliable plate
       only'. share(y) = the share of the shared genes that y moves the same way. If a has higher doses: r_other =
       the largest share over them; tier 'artifact' when r_other < NB_OTHER. At the top dose: r_other = the largest
       share over the lower doses (0 if none); when r_other < NB_OTHER: 'same mechanism' (a note, no token) when a
       and b share Tahoe moa_fine, Tahoe targets or a mechanism class (same_mechanism); else 'dose response' (a note,
       no token) when one of a's lower doses already moves >= NB_DOSE_MIN of a's NB_DOSE_TOPK strongest shared genes
       (largest |z[a]|) the same way at |z| >= NB_Z (the drug's own effect growing with the dose; b then gets no
       tier from this pair); else 'top dose'. Lower doses are never exempted: a true class member shows the
       signature at its higher doses.
    e. r_own = the largest share over b's other doses (0 if none); when r_own < NB_OTHER neither compound shows the
       genes elsewhere, and b gets the same tier with partner a. A drug-dose keeps its strongest tier (NB_TIERS
       order) and lists every partner.
    f. mask = nb_gene_mask(z, partners, gene_z): the genes that carry the token.

    wells: wells.csv; dd: drugdose.csv (drug, dose, conc, flags = the atlas flags; moa_fine, targets when present);
    sig: drug-doses x genes int8; z: pooled z (DD_z); classes: {drug: [class keys]} (mechanisms.classes_by_drug).
    Every judged pair at every distance is scored: the far pairs (3+ wells apart) give the chance rate.
    Returns a dict: per drug-dose arrays tier, partner_dd, partner, where, partners (','-joined dd rows), n_sig,
    shared, share, top_share, other_share, partner_own_share, genes, alert; mask (drug-doses x genes bool); pairs
    (the judged pairs with their statistics: a DataFrame); info (tables/info.json 'neighbour_rule')."""
    sig = np.asarray(sig, dtype=np.int8)
    Dn, gK = sig.shape
    drug = dd["drug"].astype(str).to_numpy(dtype=object)
    dose = dd["dose"].astype(str).to_numpy(dtype=object)
    conc = pd.to_numeric(dd["conc"], errors="coerce").to_numpy(dtype=np.float64)
    aflags = dd["flags"].fillna("").astype(str).to_numpy(dtype=object) if "flags" in dd else np.full(Dn, "", object)
    moa = dd["moa_fine"].fillna("").astype(str).to_numpy(dtype=object) if "moa_fine" in dd else np.full(Dn, "", object)
    tgt = dd["targets"].fillna("").astype(str).to_numpy(dtype=object) if "targets" in dd else np.full(Dn, "", object)
    salt = np.array([T.salt_base(x) for x in drug], dtype=object)
    name = np.array([f"{a} {b} {UM}" for a, b in zip(drug, dose)], dtype=object)
    P = well_pairs(wells, salt, plate_order)

    zz = np.nan_to_num(np.asarray(z, dtype=np.float32))
    s3 = (np.sign(zz) * (np.abs(zz) >= NB_Z)).astype(np.int8)
    nsig = (sig != 0).sum(axis=1).astype(np.int64)
    idx = np.flatnonzero(nsig >= NB_MIN_SIG)
    pos = np.full(Dn, -1, dtype=np.int64)
    pos[idx] = np.arange(idx.size)
    ntop = np.zeros(Dn, dtype=np.int64)
    TopP = np.zeros((idx.size, gK), dtype=np.float32)
    TopN = np.zeros((idx.size, gK), dtype=np.float32)
    for k, b in enumerate(idx):
        s = np.flatnonzero(sig[b])
        t = s[np.argsort(-np.abs(zz[b, s]), kind="stable")][:NB_TOPK]
        ntop[b] = t.size
        TopP[k, t[sig[b, t] > 0]] = 1.0
        TopN[k, t[sig[b, t] < 0]] = 1.0
    Pf, Nf = (sig[idx] > 0).astype(np.float32), (sig[idx] < 0).astype(np.float32)
    P3, N3 = (s3[idx] > 0).astype(np.float32), (s3[idx] < 0).astype(np.float32)
    SH = Pf @ P3.T + Nf @ N3.T                     # SH[a, b]: a's significant genes that b moves the same way
    TM = P3 @ TopP.T + N3 @ TopN.T                 # TM[a, b]: b's top genes that a moves the same way
    del Pf, Nf, P3, N3, TopP, TopN

    a_, b_ = P["a"].to_numpy(np.int64), P["b"].to_numpy(np.int64)
    judged = (nsig[a_] >= NB_MIN_SIG) & (nsig[b_] >= nsig[a_]) & (ntop[b_] >= 10)
    J = P[judged].reset_index(drop=True)
    a_, b_ = J["a"].to_numpy(np.int64), J["b"].to_numpy(np.int64)
    J["shared"] = SH[pos[a_], pos[b_]].astype(np.int64) if a_.size else np.zeros(0, np.int64)
    J["share"] = J["shared"] / np.maximum(nsig[a_], 1)
    J["top_share"] = (TM[pos[a_], pos[b_]] / np.maximum(ntop[b_], 1)) if a_.size else np.zeros(0)
    J["resembles"] = (J["shared"] >= NB_MIN_SHARED) & (J["share"] >= NB_SHARE) & (J["top_share"] >= NB_TOP_SHARE)

    rows_of = {}
    usable = np.array([T_UNREL not in str(f).split("; ") for f in aflags], dtype=bool)
    for i, x in enumerate(drug):
        rows_of.setdefault(x, []).append(i)
    top_dose = np.array([conc[i] >= max(conc[j] for j in rows_of[drug[i]] if usable[j] or j == i)
                         for i in range(Dn)], dtype=bool)
    ext = {c: np.full(len(J), np.nan) for c in ("other_share", "partner_own_share")}
    tiers = np.full(len(J), "", dtype=object)
    partner_tier = np.zeros(len(J), dtype=bool)
    detail = {}
    for i in np.flatnonzero(J["resembles"].to_numpy()):
        a, b = int(J.at[i, "a"]), int(J.at[i, "b"])
        sh = (sig[a] != 0) & (s3[b] == sig[a])

        def share(y):
            return float(np.mean(s3[y, sh] == sig[a, sh])) if sh.any() else 0.0
        others = [y for y in rows_of[drug[a]] if y != a and conc[y] != conc[a] and usable[y]]
        hi = sorted((y for y in others if conc[y] > conc[a]), key=lambda y: conc[y])
        lo = sorted((y for y in others if conc[y] < conc[a]), key=lambda y: conc[y])
        comp = hi if hi else lo
        r_other = max((share(y) for y in comp), default=0.0)
        own = [y for y in rows_of[drug[b]] if y != b and conc[y] != conc[b] and usable[y]]
        r_own = max((share(y) for y in own), default=0.0)
        ext["other_share"][i], ext["partner_own_share"][i] = r_other, r_own
        mech, dose_k, dose_at = None, 0, ""
        if r_other < NB_OTHER:
            if hi:
                tiers[i] = "artifact"
            else:
                mech = same_mechanism(a, b, moa, tgt, drug, classes)
                if not mech and lo:                    # its strongest shared genes at its lower doses
                    gs = np.flatnonzero(sh)
                    top = gs[np.argsort(-np.abs(zz[a, gs]), kind="stable")][:NB_DOSE_TOPK]
                    for y in lo:
                        k_ = int(np.sum(s3[y, top] == sig[a, top]))
                        if k_ > dose_k:
                            dose_k, dose_at = k_, dose[y]
                tiers[i] = ("same mechanism" if mech else "dose response" if dose_k >= NB_DOSE_MIN
                            else "top dose")
            partner_tier[i] = r_own < NB_OTHER and tiers[i] != "dose response"
        detail[i] = {"comp": comp, "has_hi": bool(hi), "own": own, "mech": mech, "r_other": r_other, "r_own": r_own,
                     "dose_k": dose_k, "dose_at": dose_at}
    J["other_share"], J["partner_own_share"] = ext["other_share"], ext["partner_own_share"]
    J["tier"] = tiers
    J["partner_tier"] = partner_tier

    # ---- per drug-dose: every touching pair with a tier gives the judged drug-dose (and, when its own other doses do
    # not show the genes either, the partner) a record; each keeps its strongest tier and lists every partner
    recs = {}
    place_of = {(int(x), int(y)): (pl, pls) for x, y, pl, pls in zip(P["a"], P["b"], P["places"], P["plates"])}
    for i in np.flatnonzero((J["cheb"].to_numpy() == 1) & (J["tier"].to_numpy() != "")):
        a, b = int(J.at[i, "a"]), int(J.at[i, "b"])
        det, tier = detail[i], J.at[i, "tier"]
        pl_a, plates = place_of.get((a, b), ([], []))
        recs.setdefault(a, []).append({
            "tier": tier, "role": "judged", "p": b, "k": int(J.at[i, "shared"]), "n": int(nsig[a]),
            "n_b": int(nsig[b]), "J": float(J.at[i, "share"]), "T": float(J.at[i, "top_share"]),
            "other": det["r_other"], "own": det["r_own"], "doses": [dose[y] for y in det["comp"]],
            "has_other": bool(det["comp"]), "top": bool(not det["has_hi"]), "mech": det["mech"],
            "where": "; ".join(pl_a), "places": list(pl_a), "plates": plates, "partner": name[b],
            "dose_k": det["dose_k"], "dose_at": det["dose_at"]})
        if J.at[i, "partner_tier"]:
            pl_b, plates_b = place_of.get((b, a), ([], []))
            kb = int(SH[pos[b], pos[a]]) if pos[b] >= 0 and pos[a] >= 0 else 0
            tb = float(TM[pos[b], pos[a]] / max(ntop[a], 1)) if pos[b] >= 0 and pos[a] >= 0 else 0.0
            mech_b = same_mechanism(b, a, moa, tgt, drug, classes) if tier == "same mechanism" else None
            recs.setdefault(b, []).append({
                "tier": tier, "role": "partner", "p": a, "k": kb, "n": int(nsig[b]), "n_b": int(nsig[a]),
                "J": kb / max(int(nsig[b]), 1), "T": tb, "other": det["r_own"], "own": det["r_other"],
                "doses": [dose[y] for y in det["own"]], "has_other": bool(det["own"]), "top": bool(top_dose[b]),
                "mech": mech_b, "where": "; ".join(pl_b), "places": list(pl_b), "plates": plates_b,
                "partner": name[a]})
    rank = {t: i for i, t in enumerate(NB_TIERS)}
    res = {"tier": np.full(Dn, "", dtype=object), "partner_dd": np.full(Dn, -1, dtype=np.int32),
           "partner": np.full(Dn, "", dtype=object), "where": np.full(Dn, "", dtype=object),
           "partners": np.full(Dn, "", dtype=object), "n_sig": nsig.astype(np.int32),
           "shared": np.full(Dn, -1, dtype=np.int32), "share": np.full(Dn, np.nan, dtype=np.float32),
           "top_share": np.full(Dn, np.nan, dtype=np.float32), "other_share": np.full(Dn, np.nan, dtype=np.float32),
           "partner_own_share": np.full(Dn, np.nan, dtype=np.float32), "genes": np.zeros(Dn, dtype=np.int32),
           "alert": np.full(Dn, "", dtype=object)}
    plist = {}
    for d, rs in recs.items():
        rs.sort(key=lambda r: (rank[r["tier"]], -r["J"], r["p"]))
        seen, ps = set(), []
        for r in rs:
            if r["p"] not in seen:
                seen.add(r["p"])
                ps.append(r["p"])
        r = rs[0]
        res["tier"][d] = r["tier"]
        res["partner_dd"][d] = r["p"]
        res["partner"][d] = r["partner"]
        res["where"][d] = r["where"]
        res["partners"][d] = ",".join(str(p) for p in ps)
        res["shared"][d] = r["k"]
        res["share"][d], res["top_share"][d] = r["J"], r["T"]
        res["other_share"][d], res["partner_own_share"][d] = r["other"], r["own"]
        plist[d] = ps
    mask = nb_gene_mask(z, plist, gene_z)
    # the chance rate (far pairs, 3+ wells apart: the same rule and tiers) x the touching pairs judged, per tier;
    # the top-dose alert states it
    cheb, orient = J["cheb"].to_numpy(), J["orient"].to_numpy()
    near, far = cheb == 1, orient == 4
    n_near, n_far = int(near.sum()), int(far.sum())
    tcol = J["tier"].to_numpy()
    passing = {t: int((near & (tcol == t)).sum()) for t in NB_TIERS}
    expected = {t: (round(float((far & (tcol == t)).sum()) / n_far * n_near, 2) if n_far else None) for t in NB_TIERS}
    for d, rs in recs.items():
        tok = rs[0]["tier"] in NB_TOKEN
        g = int(mask[d].sum()) if tok else 0
        res["genes"][d] = g
        main = dict(rs[0], g=g, chance=(expected.get(rs[0]["tier"]), passing.get(rs[0]["tier"], 0), n_far))
        txt = nb_alert(main)
        rest, seen = [], {rs[0]["p"]}
        for r in rs[1:]:
            if r["p"] in seen:
                continue
            seen.add(r["p"])
            rest.append(f"{r['partner']} ({r['where']}; {r['tier']})")
        if rest:
            more = {"artifact": " The genes they move the same way are flagged too.",
                    "top dose": " The genes they move the same way carry this alert too."}.get(rs[0]["tier"], "")
            txt += (f" It is also like {len(rest)} other neighbouring well{'s' if len(rest) > 1 else ''}: "
                    + "; ".join(rest) + "." + more)
        res["alert"][d] = txt
    res["mask"] = mask

    # ---- info.json 'neighbour_rule': counts, the chance rate from the far pairs, and the orientation table
    resm = J["resembles"].to_numpy()
    far_share = float(resm[far].mean()) if n_far else float("nan")
    orient_tab = []
    for k, o in enumerate(NB_ORIENT):
        m = orient == k
        nj, nr = int(m.sum()), int((m & resm).sum())
        sh = nr / nj if nj else float("nan")
        orient_tab.append({"orientation": o, "judged": nj, "resembling": nr, "share": round(sh, 4) if nj else None,
                           "x_far_share": round(sh / far_share, 2) if nj and far_share > 0 else None})
    dd_counts = {t: int((res["tier"] == t).sum()) for t in NB_TIERS}
    res["pairs"] = J
    res["info"] = {
        "constants": {"NB_MIN_SIG": NB_MIN_SIG, "NB_Z": NB_Z, "NB_SHARE": NB_SHARE, "NB_TOPK": NB_TOPK,
                      "NB_TOP_SHARE": NB_TOP_SHARE, "NB_MIN_SHARED": NB_MIN_SHARED, "NB_OTHER": NB_OTHER,
                      "NB_GENE_Z": gene_z, "NB_DOSE_TOPK": NB_DOSE_TOPK, "NB_DOSE_MIN": NB_DOSE_MIN},
        "pairs_judged": n_near, "pairs_passing": passing, "drugdoses": dd_counts,
        "expected_passes": expected,
        "expected_passes_rule": ("pass rate of the judged pairs 3 or more wells apart (same rule, same tiers) x the "
                                 f"{n_near} touching pairs judged: an upper bound of the chance passes, since far "
                                 "pairs include real class copies"),
        "far_pairs_judged": n_far, "orientation": orient_tab,
        "tier_drugdoses": [{"dd": int(d), "drug": str(drug[d]), "dose": str(dose[d]), "tier": res["tier"][d],
                            "partner": res["partner"][d], "partner_dd": int(res["partner_dd"][d]),
                            "where": res["where"][d], "genes": int(res["genes"][d])}
                           for d in np.flatnonzero(res["tier"] != "")]}
    return res


def _module_cols(genes, fxd, gK):
    """{module: gene cols} for CC_MODULES from atlas/effects/modules.json, which lists TOKEN ids (genes.csv 'token')."""
    p = os.path.join(fxd, "modules.json")
    if not os.path.exists(p) or "token" not in genes:
        return {}
    try:
        with open(p, encoding="utf-8") as fh:
            mods = json.load(fh)
    except (OSError, ValueError):
        return {}
    g = genes.iloc[:gK]
    tok = pd.to_numeric(g["token"], errors="coerce").to_numpy()
    out = {}
    for m in CC_MODULES:
        want = {int(t) for t in mods.get(m, []) or [] if str(t).lstrip("-").isdigit()}
        out[m] = np.flatnonzero(np.isin(tok, list(want))) if want else np.zeros(0, dtype=np.int64)
    return out


def _cc_summary(genes, fxd, gK, cc_dd, cc_only, share, cleared, lfc, sig, bS, bG, n_fit):
    """The cell-cycle rule's counts for info.json and README.md: the significant changes at the drug-doses whose only
    artifact flag is the shift and how many the rule clears (with the doubled slopes, and with the slopes as fitted
    for comparison); and, as a check, the same for the genes of the atlas's S_PHASE / G2M_PHASE modules at every
    cell-cycle-flagged drug-dose (the shift is what moves them, so they should rarely be cleared)."""
    ro = np.flatnonzero(cc_only)
    so = sig[ro]
    x1 = cc_cleared(lfc[ro], share[ro], 1.0) & so if ro.size else np.zeros((0, gK), dtype=bool)
    info = {"flag": CC_FLAG, "gene_level_text": CC_CLEARED, "safety_factor": CC_SAFETY,
            "share_max": CC_SHARE_MAX, "lfc_floor": LFC_MIN, "modules": list(CC_MODULES),
            "drugdoses_flagged": int(cc_dd.sum()), "drugdoses_cc_only": int(cc_only.sum()),
            "drugdoses_fitted": int(n_fit), "genes_with_slopes": int(np.isfinite(bS).sum()),
            "significant_at_cc_only": int(so.sum()), "cleared_at_cc_only": int((cleared[ro] & so).sum()),
            "cleared_at_cc_only_x1": int(x1.sum()),
            "significant_at_flagged": int(sig[cc_dd].sum()),
            "cleared_at_flagged": int((cleared[cc_dd] & sig[cc_dd]).sum()), "module_genes": {}}
    rc = np.flatnonzero(cc_dd)
    for m, cols in _module_cols(genes, fxd, gK).items():
        s = sig[np.ix_(rc, cols)]
        info["module_genes"][m] = {
            "genes": int(cols.size), "significant_at_cc": int(s.sum()),
            "cleared": int((cleared[np.ix_(rc, cols)] & s).sum()),
            "median_slope_S": float(np.nanmedian(bS[cols])) if np.isfinite(bS[cols]).any() else None,
            "median_slope_G2M": float(np.nanmedian(bG[cols])) if np.isfinite(bG[cols]).any() else None}
    return info


def cc_pct(share, cleared):
    """flag_strings' cc_pct for (drug-dose, gene) items: round(100 x share) where the drug-dose's cell-cycle shift is
    not the explanation of the gene's change (cleared, from cell_cycle_share), else -1. share, cleared: the items'
    values (cell_cycle_share's share and cleared at those items)."""
    return np.where(cleared, np.rint(100.0 * np.nan_to_num(share)), -1).astype(np.int64)


def line_counts(Lz, Ll, t, measured=None, masks=False):
    """The per-line counts of drug_effects and line_effects, from per-line z and log2 fold change Lz, Ll (genes x
    drug-doses x lines, float32, NaN = no value: the tensor's DDL_z / DDL_lfc). measured (lines x genes bool,
    tensor/line_measured): lines that do not truly express a gene are set to NaN first (as _run does; the tensor holds
    NaN there already). Returns (measured, up2, dn2, upT, dnT):
        measured  the line has a value (drug_effects n_lines_measured)
        up2, dn2  per-line z >= LINE_Z and lfc >= LFC_MIN, or z <= -LINE_Z and lfc <= -LFC_MIN (drug_effects
                  n_lines_up / n_lines_down: descriptive)
        upT, dnT  per-line z >= t and lfc >= STRONG_LFC, or -z >= t and -lfc >= STRONG_LFC (the line_effects rule,
                  t = the calibrated cut tables/info.json line_z_threshold; line_effects n_dd_*_all count them over
                  the drug-doses)
    as counts over the lines (int16, genes x drug-doses), or with masks=True the boolean masks themselves."""
    if measured is not None:
        meas = np.asarray(measured, dtype=bool).T[:, None, :]
        Lz = np.where(meas, Lz, np.nan)
        Ll = np.where(meas, Ll, np.nan)
    out = (np.isfinite(Lz), (Lz >= LINE_Z) & (Ll >= LFC_MIN), (Lz <= -LINE_Z) & (Ll <= -LFC_MIN),
           (Lz >= t) & (Ll >= STRONG_LFC), (-Lz >= t) & (-Ll >= STRONG_LFC))
    if masks:
        return out
    return tuple(m.sum(axis=2).astype(np.int16) for m in out)


def drug_grid(dd_drug, dd_conc):
    """The drugs of drugdose.csv in first-seen order, the drug of each drug-dose (index into them), each drug's
    drug-dose rows by ascending conc, and the grid drugs x doses (ascending conc; -1 = none) that dose patterns use."""
    drugs = list(dict.fromkeys(dd_drug))                       # first-seen order of drugdose.csv (sorted by drug)
    drug_ix = {d: i for i, d in enumerate(drugs)}
    drug_of_dd = np.array([drug_ix[d] for d in dd_drug], dtype=np.int64)
    rows_of_drug = [np.flatnonzero(drug_of_dd == i) for i in range(len(drugs))]
    rows_of_drug = [r[np.argsort(dd_conc[r], kind="stable")] for r in rows_of_drug]
    m_dose = max(len(r) for r in rows_of_drug)
    grid = np.full((len(drugs), m_dose), -1, dtype=np.int64)  # drugs x doses (ascending conc), -1 = none
    for i, r in enumerate(rows_of_drug):
        grid[i, :len(r)] = r
    return drugs, drug_of_dd, rows_of_drug, grid


def dose_patterns(z, grid, chunk=2048):
    """Dose pattern codes (into PATTERNS) per (drug, gene), both signs: dose_shape_codes over each drug's pooled z by
    ascending dose (grid from drug_grid; z = DD_z, drug-doses x genes). Returns (P_up, P_dn), int8 drugs x genes."""
    nd, m_dose = grid.shape
    gK = z.shape[1]
    P_up = np.zeros((nd, gK), dtype=np.int8)
    P_dn = np.zeros((nd, gK), dtype=np.int8)
    gsafe = np.maximum(grid, 0)
    for g0 in range(0, gK, chunk):
        g1 = min(gK, g0 + chunk)
        V = z[:, g0:g1][gsafe].astype(np.float64)                 # drugs x doses x genes
        V[grid < 0] = np.nan
        V = V.transpose(0, 2, 1).reshape(-1, m_dose)
        P_up[:, g0:g1] = dose_shape_codes(V).reshape(nd, g1 - g0)
        P_dn[:, g0:g1] = dose_shape_codes(-V).reshape(nd, g1 - g0)
    return P_up, P_dn


def _load_pooled(fxd, name, gK, dtype=np.float32):
    """atlas/effects/<name>.npy, gene columns only (drug-doses x genes), in memory."""
    return np.array(np.load(os.path.join(fxd, f"{name}.npy"), mmap_mode="r")[:, :gK], dtype=dtype)


def _flag_parts(fxd, wells, dd, gK, lfc, dd_flags):
    """The per-(drug-dose, gene) inputs of the gene-level flags, as _run uses them: poseff (DD_poseff), posunc
    (DD_posunc), pscale (_dd_gene_scale) and the cell-cycle rule (cell_cycle_share's tuple)."""
    Dn = len(dd)
    pe = _load_pooled(fxd, "DD_poseff", gK) if os.path.exists(os.path.join(fxd, "DD_poseff.npy")) \
        else np.zeros((Dn, gK), np.float32)
    pu = _load_pooled(fxd, "DD_posunc", gK, bool) if os.path.exists(os.path.join(fxd, "DD_posunc.npy")) \
        else np.zeros((Dn, gK), dtype=bool)
    ps = _dd_gene_scale(wells, fxd, Dn, gK)
    s_col, g_col = (f"{m}_lfc" for m in CC_MODULES)
    nanv = np.full(Dn, np.nan)
    cc = cell_cycle_share(lfc, dd[s_col].to_numpy(dtype=np.float64) if s_col in dd else nanv,
                          dd[g_col].to_numpy(dtype=np.float64) if g_col in dd else nanv, dd_flags, pu)
    return pe, pu, ps, cc


def translation_members(out, classes=None):
    """The drugs in a mechanism class whose effect is 'translation' (they stop protein synthesis): {drug: [class
    keys]} from mechanisms.classes_by_drug and class_info (tahoemap/data/drug_classes.json)."""
    classes = _mechanisms().classes_by_drug(out) if classes is None else classes
    res = {}
    for d, ks in classes.items():
        tl = [k for k in ks if _mechanisms().class_info(k).get("effect") == "translation"]
        if tl:
            res[str(d)] = tl
    return res


def flags_of_record(atlas_flags, nb_tier, tl_dd):
    """The drug-doses' flags of record: the atlas flags (drugdose.csv, verbatim), then NB_FLAG (tier 'artifact') or
    NB_TOP (tier 'top dose') of the neighbouring-well rule, then TL_DD for a translation inhibitor; '; '-joined.
    Every reader uses these (dd_flags_of_record)."""
    res = []
    for f, t, tl in zip(atlas_flags, nb_tier, tl_dd):
        toks = [x for x in str(f or "").split("; ") if x]
        if t in NB_TOKEN:
            toks.append(NB_TOKEN[t])
        if tl:
            toks.append(TL_DD)
        res.append("; ".join(toks))
    return np.array(res, dtype=object)


def _tables_v5(out, n):
    """tables/drugdoses.parquet (flags, nb_partners) when the tables stage's stamp is version >= 5 and the table has
    one row per drugdose.csv row (n), else None."""
    st = read_stamp(out, "tables")
    p = os.path.join(out, "tables", "drugdoses.parquet")
    try:
        if not st or int(st.get("version", 0) or 0) < 5 or not os.path.exists(p):
            return None
        t = pd.read_parquet(p, columns=["flags", "nb_partners"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return t if len(t) == n else None


def dd_flags_of_record(out):
    """The drug-doses' flags of record, one string per atlas/effects/drugdose.csv row: tables/drugdoses.parquet
    'flags' when the tables stage's stamp is version >= 5 and its row count equals drugdose.csv's; else drugdose.csv's
    flags (an output made before tables version 5, which had no neighbouring-well or translation tokens)."""
    dd = pd.read_csv(os.path.join(out, "atlas", "effects", "drugdose.csv"), usecols=["flags"], dtype={"flags": str},
                     keep_default_na=False, na_values=[""])
    base = dd["flags"].fillna("").astype(str).to_numpy(dtype=object)
    t = _tables_v5(out, len(base))
    return base if t is None else t["flags"].fillna("").astype(str).to_numpy(dtype=object)


def legacy_dd_flags(atlas_flags, tiers):
    """The legacy drug-dose flags of record: core's legacy drugdose.csv flags plus the neighbour token of the tier
    (a registry id, NB_TOKEN); no translation-inhibitor token (20-tables 6.3)."""
    return flags_of_record(atlas_flags, tiers, np.zeros(len(tiers), dtype=bool))


def scale_design(out, D):
    """The e1e107c _dd_gene_scale inputs from core's legacy atlas/effects/wells.csv: per well its drugdose_row, whether
    it is used in it and its plate_scale_group_id; the weights 1 / used wells of the drug-dose (sparse D x N)."""
    w = pd.read_csv(os.path.join(out, "atlas", "effects", "wells.csv"),
                    usecols=["drugdose_row", "used_in_drugdose", "plate_scale_group_id"])
    N = len(w)
    ddr = pd.to_numeric(w["drugdose_row"], errors="coerce").fillna(-1).to_numpy(np.int64)
    m = _as_bool(w["used_in_drugdose"]) & (ddr >= 0) & (ddr < D)
    nw = np.bincount(ddr[m], minlength=D).astype(np.float64)
    agg = sp.csr_matrix((1.0 / nw[ddr[m]], (ddr[m], np.flatnonzero(m))), shape=(D, N))
    gid = pd.to_numeric(w["plate_scale_group_id"], errors="coerce").fillna(-1).to_numpy(np.int64)
    return {"D": D, "N": N, "agg": agg, "nw": nw, "gid": gid}


def _cols_of(out, name, g0, g1, dtype=np.float32):
    p = os.path.join(out, "atlas", "effects", f"{name}.npy")
    if not os.path.exists(p):
        return None
    m = np.load(p, mmap_mode="r")
    try:
        return np.array(m[:, g0:g1], dtype=dtype)
    finally:
        mm = getattr(m, "_mmap", None)
        if mm is not None:
            mm.close()
        del m


def flag_input_cols(out, g0, g1, partners, design, z=None, poseff=None):
    """The per-(drug-dose, gene) inputs of flag_strings for the gene columns g0:g1 (20-tables 6.3): posunc (core's
    legacy DD_posunc), poseff (DD_poseff), pscale (e1e107c _dd_gene_scale on plate_scale_gene and the legacy wells.csv)
    and nb (nb_gene_mask of DD_z over the partners). tables._legacy_units passes its in-memory z / poseff slices;
    gene_flag_inputs reads them; both give the same arrays."""
    D = design["D"]
    c = g1 - g0
    pe = poseff if poseff is not None else _cols_of(out, "DD_poseff", g0, g1)
    if pe is None:
        pe = np.zeros((D, c), np.float32)
    pu = _cols_of(out, "DD_posunc", g0, g1, bool)
    if pu is None:
        pu = np.zeros((D, c), dtype=bool)
    FG = _cols_of(out, "plate_scale_gene", g0, g1)
    gid = design["gid"]
    fw = np.ones((design["N"], c), dtype=np.float32)
    if FG is not None:
        ok = gid >= 0
        fw[ok] = FG[gid[ok]]
    ps = np.asarray(design["agg"] @ fw, dtype=np.float32)
    ps[design["nw"] == 0] = 1.0
    zz = z if z is not None else _cols_of(out, "DD_z", g0, g1)
    nbm = nb_gene_mask(zz, partners) if partners else np.zeros((D, c), dtype=bool)
    return {"posunc": pu, "poseff": np.asarray(pe, dtype=np.float32), "pscale": ps, "nb": nbm}


def gene_flag_inputs(out, lfc=None):
    """The inputs of flag_strings for every (drug-dose, gene) of a finished run (the converted tables stage's legacy
    units use the same flag_input_cols): a dict with dd_flags (tables/drugdoses.parquet flags), posunc, poseff, pscale,
    cc_share (NaN: no cell-cycle share), cc_cleared (False), nb, rise (DD_lfc > 0), cc_dd (False) and gK (every gene
    token). flag_strings(dd_flags, d, posunc[d, g], poseff[d, g], pscale[d, g], cc_pct(cc_share[d, g],
    cc_cleared[d, g]), nb[d, g], rise[d, g]) is the 'flags' of drug_effects at (d, g) (and its clean)."""
    dd = pd.read_csv(os.path.join(out, "atlas", "effects", "drugdose.csv"), usecols=["flags"], dtype={"flags": str},
                     keep_default_na=False, na_values=[""])
    Dn = len(dd)
    atlas_flags = dd["flags"].fillna("").astype(str).to_numpy(dtype=object)
    t = _tables_v5(out, Dn)
    dd_flags = atlas_flags if t is None else t["flags"].fillna("").astype(str).to_numpy(dtype=object)
    partners = {} if t is None else parse_partners(t["nb_partners"].fillna("").astype(str).tolist(), Dn)
    zf = np.load(os.path.join(out, "atlas", "effects", "DD_z.npy"), mmap_mode="r")
    gK = int(zf.shape[1])
    del zf
    design = scale_design(out, Dn)
    f = flag_input_cols(out, 0, gK, partners, design)
    if lfc is None:
        lfc = _cols_of(out, "DD_lfc", 0, gK)
    with np.errstate(invalid="ignore"):
        rise = np.asarray(lfc[:, :gK]) > 0
    return {"dd_flags": dd_flags, "posunc": f["posunc"], "poseff": f["poseff"], "pscale": f["pscale"],
            "cc_share": np.full((Dn, gK), np.nan, dtype=np.float32), "cc_cleared": np.zeros((Dn, gK), dtype=bool),
            "nb": f["nb"], "rise": rise, "cc_dd": np.zeros(Dn, dtype=bool), "gK": gK}


def legacy_trusted(dd_flags):
    """drug_line_response abundance_trusted (no ABUNDANCE_UNTRUSTED token in the legacy flags of record) and the
    legacy boolean of the flags (no ARTIFACT_FLAGS token), per drug-dose."""
    trusted = np.array([not any(x in str(f).split("; ") for x in ABUNDANCE_UNTRUSTED) for f in dd_flags], dtype=bool)
    ok = np.array([not has_artifact(f) for f in dd_flags], dtype=bool)
    return trusted, ok


def __getattr__(name):
    if name == "DOCS":
        from .schema_parts import tables as S
        return {f.path.split("/")[-1]: (f.definition, {c.name: c.definition for c in f.columns})
                for f in S.FILESPECS if f.kind == "parquet"}
    if name == "LEGACY_COLUMNS":
        from .schema_parts import tables as S
        return {f.path.split("/")[-1]: [c.name for c in f.columns if str(c.definition).startswith("legacy:")]
                for f in S.FILESPECS if f.kind == "parquet"}
    raise AttributeError(f"module 'tahoemap.tables_legacy' has no attribute {name!r}")


def _used_wells(wells, plates):
    """The used wells of every drug-dose: (drug-dose row, plate index in plates.csv order, well name) per well that is
    used in its drug-dose (wells.csv used_in_drugdose, drugdose_row >= 0), as three arrays."""
    ddr = pd.to_numeric(wells["drugdose_row"], errors="coerce").fillna(-1).to_numpy(np.int64)
    pix = {p: i for i, p in enumerate(plates["plate"].astype(str))}
    wp = wells["plate"].astype(str).map(pix).fillna(-1).to_numpy(np.int64)
    m = _as_bool(wells["used_in_drugdose"]) & (ddr >= 0) & (wp >= 0)
    return ddr[m], wp[m], wells["well"].astype(str).to_numpy(dtype=object)[m]


def _dmso_offset(fxd, wells, plates, dd, gK):
    """The DMSO sign check's offset: off[d, g] = the mean over drug-dose d's used wells of atlas/effects/
    plate_offset.npy[plate of the well, g] (how far the plate's DMSO wells sit below its drug-well median; NaN when
    any of them is NaN, or without plate_offset.npy), so that lfc + off is a rough DMSO-referenced log2 fold change.
    Returns off (drug-doses x genes float32), the used wells per drug-dose (drugdose.csv n_wells when present) and
    the plate indices (plates.csv order) of each drug-dose's used wells."""
    Dn = len(dd)
    d_, p_, _w = _used_wells(wells, plates)
    nw = np.bincount(d_, minlength=Dn)
    n_wells = pd.to_numeric(dd["n_wells"], errors="coerce").fillna(0).to_numpy(np.int64) if "n_wells" in dd else nw
    dd_plates = [[] for _ in range(Dn)]
    for d, p in sorted(set(zip(d_.tolist(), p_.tolist()))):
        dd_plates[d].append(p)
    off = np.full((Dn, gK), np.nan, dtype=np.float32)
    path = os.path.join(fxd, "plate_offset.npy")
    if os.path.exists(path):
        PO = np.load(path, mmap_mode="r")
        if PO.shape[0] == len(plates) and d_.size:
            agg = sp.csr_matrix((1.0 / nw[d_], (d_, p_)), shape=(Dn, len(plates)))
            off = np.asarray(agg @ np.asarray(PO[:, :gK], dtype=np.float64), dtype=np.float32)
            off[nw == 0] = np.nan
        else:
            log(f"  {path} has {PO.shape[0]} rows, plates.csv {len(plates)}: lfc_vs_dmso left NaN")
    else:
        log(f"  {path} not found: lfc_vs_dmso left NaN")
    return off, n_wells, dd_plates


def dose_plates_text(doses, wells_of_dose):
    """drugs.parquet dose_plates: '0.05: plate10 G1 / 0.5: plate11 G1 / 5: plate12 G1' (ascending dose; per dose its
    used wells as 'plate well', ', '-joined; 'no used well' when none). wells_of_dose: per dose a list of (plate,
    well)."""
    parts = []
    for dz, ws in zip(doses, wells_of_dose):
        parts.append(f"{dz}: " + (", ".join(f"{p} {w}" for p, w in ws) if ws else "no used well"))
    return " / ".join(parts)


def line_selectivity(n_genes, measured):
    """drug_line_response's rel_log2 and sel_z from n_genes (drug-doses x lines; genes with |per-line z| >= the
    calibrated cut) and measured (bool, the same shape: a per-line profile exists):
        rel_log2 = log2((n_genes + 1) / (median over the line's measured drug-doses of n_genes + 1)): how many genes
                   this drug-dose moves in the line, against what the line's typical drug-dose moves there
        sel_z    = (rel_log2 - median over the drug-dose's measured lines) / max(1.4826 x MAD over those lines,
                   SEL_MAD_FLOOR): how far the line stands out among the lines of this drug-dose
    NaN where not measured. Returns (rel_log2, sel_z), float64."""
    ng = np.where(measured, np.asarray(n_genes, dtype=np.float64), np.nan)
    with warnings.catch_warnings(), np.errstate(invalid="ignore", divide="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        line_med = np.nanmedian(ng, axis=0)
        rel = np.log2((ng + 1.0) / (line_med[None, :] + 1.0))
        med = np.nanmedian(rel, axis=1)
        mad = np.nanmedian(np.abs(rel - med[:, None]), axis=1)
    sel = (rel - med[:, None]) / np.maximum(1.4826 * np.nan_to_num(mad), SEL_MAD_FLOOR)[:, None]
    return rel, np.where(measured, sel, np.nan)


def selective_mask(sel_z, n_genes):
    """drug_line_response 'selective': sel_z >= SEL_Z and n_genes >= SEL_MIN_GENES."""
    with np.errstate(invalid="ignore"):
        return (np.nan_to_num(np.asarray(sel_z, np.float64), nan=-np.inf) >= SEL_Z) & \
            (np.asarray(n_genes) >= SEL_MIN_GENES)


def chembl_release(out):
    """'ChEMBL 37' from reference/sources.json (the ChEMBL release the drug annotations came from), else 'ChEMBL'."""
    p = os.path.join(out, "reference", "sources.json")
    try:
        with open(p, encoding="utf-8") as fh:
            src = json.load(fh)
    except (OSError, ValueError):
        return "ChEMBL"
    rel = str(((src.get("sources") or {}).get("chembl") or {}).get("chembl_release") or "")
    rel = rel.replace("ChEMBL_", "").replace("chembl_", "").strip()
    return f"ChEMBL {rel}" if rel else "ChEMBL"


def annotation_counts(drugs_df):
    """README / info.json counts of the drug annotations in drugs.parquet."""
    def ne(c):
        return int((drugs_df[c].fillna("").astype(str) != "").sum()) if c in drugs_df else 0
    st = drugs_df["annotation_status"].fillna("").astype(str).str.split("; ").explode() \
        if "annotation_status" in drugs_df else pd.Series([], dtype=object)
    known = int(sum(_mechanisms().known_mechanism(x) for x in drugs_df["chembl_mechanisms"])) \
        if "chembl_mechanisms" in drugs_df \
        else 0
    return {"drugs": int(len(drugs_df)), "chembl_matched": ne("chembl_id"), "with_chembl_mechanism": known,
            "with_mechanism_class": ne("mechanism_classes"), "alerts": ne("annotation_alert"),
            "notes": ne("annotation_note"),
            "status": {str(k): int(v) for k, v in st[st != ""].value_counts().items()}}


def _not_members_tl():
    """{class: {molecule key: reason}} of tahoemap/data/drug_classes.json not_members for the classes whose effect is
    'translation'."""
    rules = _mechanisms().load_rules()
    nm = rules.get("not_members", {}) or {}
    return {k: dict(v) for k, v in nm.items() if not k.startswith("_") and isinstance(v, dict)
            and _mechanisms().class_info(k).get("effect") == "translation"}


def replicate_plates(wells, plate_names):
    """Replicate plates: pairs of plates that share at least half of the drug-doses (used wells) of one of them:
    [{'plates': [p, q], 'drugdoses_shared', 'drugdoses': [on p, on q]}] in plate order."""
    d_, p_, _w = _used_wells(wells, pd.DataFrame({"plate": plate_names}))
    sets = [set(d_[p_ == i].tolist()) for i in range(len(plate_names))]
    res = []
    for i, si in enumerate(sets):
        for j in range(i + 1, len(sets)):
            k = len(si & sets[j])
            if k and k >= 0.5 * min(len(si), len(sets[j])):
                res.append({"plates": [plate_names[i], plate_names[j]], "drugdoses_shared": int(k),
                            "drugdoses": [len(si), len(sets[j])]})
    return res


def write_gmt(path, drug, dose, flags, symbol, sig_up, sig_dn):
    """tables/drugdose_signatures.gmt: per drug-dose two gene sets, '<drug> <dose> µM up' and '... down', holding every
    gene whose call is up / down (q < Q_CUT and fold >= 1.2 that way; no cap; symbols, each once). The description
    field gives the drug-dose row, the rule and the flags of record. A set with no gene is not written (an empty line
    breaks some tools); the counts say how many. Returns the counts for info.json."""
    rows, n_empty = [], 0
    for d in range(len(drug)):
        for word, S, rule in (("up", sig_up, "fold >= 1.2"), ("down", sig_dn, "fold <= 1/1.2")):
            g = np.flatnonzero(S[d])
            if not g.size:
                n_empty += 1
                continue
            genes = list(dict.fromkeys(str(symbol[i]) for i in g if str(symbol[i])))
            desc = (f"dd {d}: {len(genes)} genes with q < {Q_CUT:g} and {rule} (tables/drug_effects.parquet); flags: "
                    f"{flags[d] or 'none'}")
            rows.append("\t".join([f"{drug[d]} {dose[d]} {UM} {word}", desc] + genes))
    _write_text(path, "\n".join(rows) + ("\n" if rows else ""))
    return {"file": "drugdose_signatures.gmt", "sets": 2 * len(drug), "written": len(rows),
            "empty_not_written": n_empty}


# ----------------------------------------------------------------------------- helpers
def _nanmedian_last(V):
    """Median over the last axis ignoring NaN (sort-based; NaN sorts last); all-NaN -> NaN. Also the counts."""
    k = np.isfinite(V).sum(axis=-1)
    S = np.sort(V, axis=-1)
    lo = np.take_along_axis(S, np.maximum((k - 1) // 2, 0)[..., None], axis=-1)[..., 0]
    hi = np.take_along_axis(S, np.maximum(k // 2, 0)[..., None], axis=-1)[..., 0]
    return np.where(k > 0, (lo + hi) / 2, np.nan), k


def _corr_with(W, v, chunk=4096):
    """Pearson r of every column of W with v over the rows where both are finite (NaN with < 3 such rows)."""
    v = np.asarray(v, dtype=np.float64)
    fv = np.isfinite(v)
    out = np.full(W.shape[1], np.nan, dtype=np.float32)
    for g0 in range(0, W.shape[1], chunk):
        x = np.asarray(W[:, g0:g0 + chunk], dtype=np.float64)
        m = np.isfinite(x) & fv[:, None]
        n = m.sum(axis=0).astype(np.float64)
        xm = np.where(m, x, 0.0)
        vm = np.where(m, np.where(fv, v, 0.0)[:, None], 0.0)
        sx, sv = xm.sum(axis=0), vm.sum(axis=0)
        nn = np.maximum(n, 1)
        cov = (xm * vm).sum(axis=0) - sx * sv / nn
        vx = (xm * xm).sum(axis=0) - sx * sx / nn
        vv = (vm * vm).sum(axis=0) - sv * sv / nn
        ok = (n >= 3) & (vx > 0) & (vv > 0)
        out[g0:g0 + chunk] = np.where(ok, cov / np.sqrt(np.where(ok, vx * vv, 1.0)), np.nan)
    return out


def _dd_gene_scale(wells, fxd, Dn, gK):
    """Drug-doses x genes: the mean over the drug-dose's used wells of the gene's z divisor (plate_scale_gene.npy row
    of the well's plate group; 1 without a group) - atlas_core.FX.gene_plate_scale for every gene at once."""
    N = len(wells)
    ddr = wells["drugdose_row"].to_numpy(dtype=np.int64)
    m = wells["used_in_drugdose"].to_numpy(dtype=bool) & (ddr >= 0)
    nw = np.bincount(ddr[m], minlength=Dn).astype(np.float64)
    agg = sp.csr_matrix((1.0 / nw[ddr[m]], (ddr[m], np.flatnonzero(m))), shape=(Dn, N))
    p = os.path.join(fxd, "plate_scale_gene.npy")
    if "plate_scale_group_id" in wells and os.path.exists(p):
        gid = wells["plate_scale_group_id"].to_numpy(dtype=np.int64)
        FG = np.load(p, mmap_mode="r")
        fw = np.ones((N, gK), dtype=np.float32)
        ok = gid >= 0
        fw[ok] = np.asarray(FG[:, :gK], dtype=np.float32)[gid[ok]]
    else:
        f = wells["plate_scale"].to_numpy(dtype=np.float32) if "plate_scale" in wells else np.ones(N, np.float32)
        fw = np.repeat(f[:, None], gK, axis=1)
    out = np.asarray(agg @ fw, dtype=np.float32)
    out[nw == 0] = 1.0
    return out


def calibrate_line_z(DZ, z, clean, measured, chunk):
    """The per-line |z| cut t (module docstring, 'Per-line significance'). DZ = tensor DDL_z (genes x drug-doses x
    lines), z = pooled DD_z and clean = clean matrix (drug-doses x genes), measured = tensor line_measured (lines x
    genes). Null = per-line z of the (gene, clean drug-dose) pairs with pooled |z| < NULL_POOLED_Z, over up to
    CAL_MAX_GENES evenly spaced genes. Returns the dict stored in tables/info.json."""
    gK = z.shape[1]
    gsel = np.unique(np.linspace(0, gK - 1, min(gK, CAL_MAX_GENES)).round().astype(np.int64))
    nb = int(round(CAL_Z_MAX / CAL_STEP)) + 1
    h_pos = np.zeros(nb, dtype=np.int64)                         # histogram of z >= 0 by floor(z / CAL_STEP)
    h_neg = np.zeros(nb, dtype=np.int64)                         # the same for -z, z < 0
    for i in range(0, gsel.size, chunk):
        gs = gsel[i:i + chunk]
        Zl = np.asarray(DZ[gs], dtype=np.float32)                # genes x drug-doses x lines
        null = (clean[:, gs] & (np.abs(z[:, gs]) < NULL_POOLED_Z)).T[:, :, None] & measured[:, gs].T[:, None, :]
        v = Zl[null & np.isfinite(Zl)]
        b = np.minimum((np.abs(v) / CAL_STEP).astype(np.int64), nb - 1)
        h_pos += np.bincount(b[v >= 0], minlength=nb)
        h_neg += np.bincount(b[v < 0], minlength=nb)
        del Zl, null, v, b
    n = int(h_pos.sum() + h_neg.sum())
    n_clean = int(np.median(clean.sum(axis=0))) if gK else 0      # clean drug-doses of the typical gene
    grid = np.round(np.arange(nb) * CAL_STEP, 6)

    def tail(h):                                                 # P(value >= grid[k]) for every k
        return np.cumsum(h[::-1])[::-1] / max(n, 1)

    p_abs, p_up, p_dn = tail(h_pos + h_neg), tail(h_pos), tail(h_neg)
    ok = np.flatnonzero((grid >= LINE_Z_FLOOR) & (p_abs * n_clean <= LINE_CHANCE_MAX))
    k = int(ok[0]) if ok.size else nb - 1
    if n == 0:
        k = int(np.searchsorted(grid, LINE_Z_FLOOR))
    t = float(grid[k])

    def at(pp):                                                  # the tail at a few round values, for the docs
        return {f"{x:g}": (float(pp[int(np.searchsorted(grid, x))]) if n else None) for x in (2, 3, 4, 5, 6, 8, 10)}
    k2 = int(np.searchsorted(grid, LINE_Z))
    return {"line_z_threshold": t, "line_fold_min": STRONG_LFC,
            "line_z_expected_chance": float(p_abs[k] * n_clean) if n else None,
            "line_z_expected_chance_all": float(p_abs[k] * z.shape[0]) if n else None,
            "line_z_method": (f"smallest |z| on a {CAL_STEP:g} grid, >= {LINE_Z_FLOOR:g}, with P(|per-line z| >= t) x "
                              f"(clean drug-doses of the typical gene, {n_clean}) <= {LINE_CHANCE_MAX:g}; null = "
                              f"per-line z of (gene, clean drug-dose) pairs with pooled |z| < {NULL_POOLED_Z:g} in "
                              f"{gsel.size} evenly spaced genes ({n:,} values); both directions counted"),
            "line_z_n_clean_drugdoses": n_clean, "line_z_null_values": n, "line_z_null_genes": int(gsel.size),
            "line_z_null_tail": at(p_abs), "line_z_null_tail_up": at(p_up), "line_z_null_tail_down": at(p_dn),
            "lines_up_chance_rate": float(p_up[k2]) if n else None,
            "lines_down_chance_rate": float(p_dn[k2]) if n else None,
            "lines_up_rule": f"descriptive: per-line z >= {LINE_Z:g} and fold >= 1.2 (drug_effects n_lines_up)"}


def _z_gap(Zc, comp):
    """Per gene (column of Zc, rows = drug-doses, -inf = not eligible): the best z minus the best z of any other
    compound (NaN unless two compounds have a value)."""
    order = np.argsort(comp, kind="stable")
    cs = comp[order]
    starts = np.flatnonzero(np.r_[True, cs[1:] != cs[:-1]])
    if starts.size < 2:
        return np.full(Zc.shape[1], np.nan, dtype=np.float32)
    M = np.maximum.reduceat(Zc[order], starts, axis=0)
    P = np.partition(-M, 1, axis=0)[:2]
    t1, t2 = -P[0], -P[1]
    return np.where(np.isfinite(t1) & np.isfinite(t2), t1 - t2, np.nan).astype(np.float32)


def _line_lists(names, V, M, sign, cap=MAX_LINES_LISTED):
    """Per row: the names of the lines where M holds, strongest (sign * V largest) first, at most cap, ', '-joined."""
    S = np.where(M, sign * V, -np.inf)
    k = min(cap, S.shape[1])
    o = np.argsort(-S, axis=1, kind="stable")[:, :k]
    cnt = np.minimum(M.sum(axis=1), k)
    nm = names[o]
    out = np.full(len(S), "", dtype=object)
    for i in np.flatnonzero(cnt):
        out[i] = ", ".join(nm[i, :cnt[i]])
    return out


def _top_k(S, k):
    """Per row of S: column indices of the k largest finite values, largest first, and the values (-inf = none)."""
    k = min(k, S.shape[1])
    part = np.argpartition(-S, k - 1, axis=1)[:, :k]
    vals = np.take_along_axis(S, part, axis=1)
    o = np.argsort(-vals, axis=1, kind="stable")
    return np.take_along_axis(part, o, axis=1), np.take_along_axis(vals, o, axis=1)


def _ext(arr, fill=None):
    """arr with one extra element (fill) at the end, so that index -1 ... is mapped to it via np.where(i < 0, n, i)."""
    a = np.asarray(arr, dtype=object)
    return np.append(a, np.array([fill], dtype=object))


def _pick(arr, idx, fill=None):
    idx = np.asarray(idx)
    return _ext(arr, fill)[np.where(idx < 0, len(arr), idx)]


def _well_key(w):
    s = T.slot_from_well(w)
    return (s if np.isfinite(s) else 999.0, str(w))


def _write_text(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    replace_file(tmp, path)


def _file_index(atl):
    p = os.path.join(atl, "file_index.json")
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _read_meta(fi, key, cols):
    files = [f for f in fi.get(key, []) or [] if os.path.exists(f)]
    if not files:
        return None
    try:
        return T.read_tables(files, cols)
    except Exception as e:  # noqa: BLE001  (metadata is optional: log and go on)
        log(f"  could not read the {key} metadata ({e}); going on without it")
        return None


TP53_NOT_RECORDED = "not recorded"     # no TP53 alteration in the metadata (driver alterations only): presumed wild
#                                         type, not confirmed. Before tables version 5 this read 'wild type'.


def _tp53_status(lines, fi):
    """'altered' (a TP53 row in the Tahoe cell-line metadata), 'not recorded' (the line is there without one: the
    metadata lists driver alterations only, so this is presumed wild type, not confirmed), 'unknown' (the line is not
    in the metadata). Without the metadata file, lines.csv's drivers list is read the same way."""
    cl = _read_meta(fi, "cell_line", ["Cell_ID_Cellosaur", "Driver_Gene_Symbol"])
    ids = lines["cell_line_id"].astype(str)
    if cl is not None and "Cell_ID_Cellosaur" in cl and "Driver_Gene_Symbol" in cl:
        cid = cl["Cell_ID_Cellosaur"].astype(str)
        present = set(cid)
        altered = set(cid[cl["Driver_Gene_Symbol"].astype(str).str.strip().str.upper() == "TP53"])
        return (np.where(ids.isin(altered), "altered", np.where(ids.isin(present), TP53_NOT_RECORDED, "unknown")),
                "metadata")
    drv = lines["drivers"].fillna("").astype(str) if "drivers" in lines else pd.Series([""] * len(lines))
    st = np.where(drv.str.contains(r"(?:^|; )TP53\(", regex=True), "altered",
                  np.where(drv.str.len() > 0, TP53_NOT_RECORDED, "unknown"))
    return st, "lines.csv drivers"


def _lowest_active(doses, nsig, min_genes=MIN_ACTIVE_GENES):
    """The lowest dose such that it and every higher dose have >= min_genes significant genes (ascending conc);
    'low dose only (noise?)' when only lower doses do; '' when no dose does (as the old atlas drug summary)."""
    act = np.asarray(nsig) >= min_genes
    if not act.any():
        return ""
    if not act[-1]:
        return "low dose only (noise?)"
    k = len(act) - 1
    while k > 0 and act[k - 1]:
        k -= 1
    return str(doses[k])


# ----------------------------------------------------------------------------- schema of the streamed table
DRUG_EFFECTS_SCHEMA = pa.schema([
    ("col", pa.int32()), ("symbol", pa.string()), ("dd", pa.int32()), ("drug", pa.string()), ("dose", pa.string()),
    ("conc", pa.float64()), ("lfc", pa.float32()), ("fold", pa.float32()), ("z", pa.float32()),
    ("q_up", pa.float32()), ("q_down", pa.float32()), ("flags", pa.string()), ("clean", pa.bool_()),
    ("n_lines_measured", pa.int16()), ("n_lines_up", pa.int16()), ("n_lines_down", pa.int16()),
    ("lines_up", pa.string()), ("lines_down", pa.string()), ("pattern_up", pa.string()),
    ("pattern_down", pa.string()), ("cc_share", pa.float32()), ("n_wells", pa.int8()),
    ("lfc_vs_dmso", pa.float32())])


# ----------------------------------------------------------------------------- the stage
