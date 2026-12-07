"""Plants of package core (plan/spec/10-core.md 12.2) for the shared fixture of run_tests.py.

Metadata plants only: they edit the metadata tables, never a cell, so every count of the expression files reads as
without them. The plants that stop the build (unit_conflict, sample_conflict, marker, token_overflow,
unreadable_file), the ones that rewrite expression files (no_line_id, split_plate_file, tied_barcode) and the ones
that change cells, counts, doses or wells of the shared fixture (small_line, few_comp_genes, nan_conc_dose,
tied_group_size, lone_row_well, few_called, huge_z; constant_token as a constant W1 column) are built by
tests/test_core_rules.py in its own scratch folders (its planted run), so the other packages' fixture tests read
the same data as before.

    extra_zero_tokens   gene metadata rows for 3 token ids after the largest one (never read): G grows by 3
    duplicate_gene_row  a second gene metadata row for one token with another symbol and ensembl id
    two_conc_pairs      one non-vehicle sample's drugname_drugconc with two (conc, unit) pairs of one unit; the
                        first pair is the source's own, so conc_source is unchanged
"""

import numpy as np
import pandas as pd

from . import Plant

PLANTS = [
    Plant("extra_zero_tokens", "core", 2010, "metadata", "3 gene metadata rows, 0 reads"),
    Plant("duplicate_gene_row", "core", 2011, "metadata", "1 token, 2 gene metadata rows"),
    Plant("two_conc_pairs", "core", 2012, "metadata", "1 sample, 2 concentration pairs"),
]
N_EXTRA = 3
VEHICLE = "DMSO_TF"
_STATE = {}


def metadata(ctx, frames):
    g = frames["gene_metadata"]
    tok = pd.to_numeric(g["token_id"]).to_numpy(np.int64)
    top = int(tok.max())
    extra = [top + 1 + i for i in range(N_EXTRA)]
    add = pd.DataFrame({"gene_symbol": [f"ZEROREAD{i + 1}" for i in range(N_EXTRA)],
                        "ensembl_id": [f"ENSG0000099{9900 + i}" for i in range(N_EXTRA)],
                        "token_id": np.array(extra, dtype=np.int64)})
    # duplicate_gene_row: the token of the last SYNTH filler row that no design list of the generator names (so no
    # planted gene set holds it; a fixed rule, no random draw)
    sym = g["gene_symbol"].astype(str)
    used = _named_symbols(ctx, len(sym))
    synth = [i for i in np.flatnonzero(sym.str.startswith("SYNTH").to_numpy()) if sym.iloc[i] not in used]
    r = int(synth[-1]) if synth else int(np.argmax(tok))
    dup_tok, dup_sym = int(tok[r]), str(sym.iloc[r])
    dup = pd.DataFrame({"gene_symbol": [dup_sym + "B"], "ensembl_id": [str(g["ensembl_id"].iloc[r]) + "B"],
                        "token_id": np.array([dup_tok], dtype=np.int64)})
    frames["gene_metadata"] = pd.concat([g, add, dup], ignore_index=True)   # the generator writes frames[...]
    _STATE["extra"] = extra
    _STATE["dup"] = {"token": dup_tok, "symbols": sorted([dup_sym, dup_sym + "B"])}
    # two_conc_pairs: one sample of a non-vehicle drug, chosen by the plant's stream among the sorted samples
    s = frames["sample_metadata"]
    cand = sorted(s.loc[s["drug"].astype(str).str.strip() != VEHICLE, "sample"].astype(str).tolist())
    pick = cand[int(ctx.rng(0).integers(len(cand)))] if cand else None
    if pick is not None:
        i = s.index[s["sample"].astype(str) == pick][0]
        old = str(s.at[i, "drugname_drugconc"])
        inner = old.strip()
        if inner.startswith("[") and inner.endswith("]"):
            inner = inner[1:-1]
        first = inner.strip()
        name = first[1:].split(",", 1)[0]
        new = f"[{first}, ({name}, 0.001, 'uM')]"
        s.at[i, "drugname_drugconc"] = new
        _STATE["pairs"] = {"sample": pick, "value": new, "n_conc_pairs": 2}


def _named_symbols(ctx, n_genes):
    """Every string held by the generator's design object in a list, set or dict shorter than half the gene list
    (gene sets, plant genes, direction targets), one level deep."""
    ds = ctx.design.get("design")
    out = set()

    def take(v):
        if isinstance(v, str):
            out.add(v)
        elif isinstance(v, (list, tuple, set)) and len(v) < n_genes // 2:
            out.update(x for x in v if isinstance(x, str))
        elif isinstance(v, dict) and len(v) < n_genes // 2:
            out.update(x for x in v if isinstance(x, str))
            for x in v.values():
                if isinstance(x, str):
                    out.add(x)
                elif isinstance(x, (list, tuple, set)) and len(x) < n_genes // 2:
                    out.update(y for y in x if isinstance(y, str))
    for v in (vars(ds).values() if ds is not None else ()):
        take(v)
    return out


def truth(ctx):
    return {"extra_zero_tokens": list(_STATE.get("extra", [])),
            "duplicate_gene_row": dict(_STATE.get("dup", {})),
            "two_conc_pairs": dict(_STATE.get("pairs", {}))}
