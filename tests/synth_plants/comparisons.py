"""Plants of package comparisons (plan/spec/40-comparisons.md 8.1) for the shared fixture of run_tests.py.

The generator already plants what the comparisons checks read; this module re-declares them by name (no hook touches
cells, so no count changes) and writes their identities under the truth section plants.comparisons, numbers and base
identities only (gene symbols and token keys, line names, factors; no expected text):

    nfe2l2_level             NFE2L2's level per line (a factor per line) and the NRF2 targets whose response to the
                             3 NRF2-planted drugs scales with it
    gluco_coactivator_null   one gene absent (ambient only) in 6 lines; its partners respond x0.25 to the
                             glucocorticoids in those lines
It adds no plant.
"""

from . import Plant

PLANTS = [
    Plant("nfe2l2_level", "comparisons", 2300, "expression", "1 gene, 18 lines level factors, 40 targets, 3 drugs"),
    Plant("gluco_coactivator_null", "comparisons", 2301, "expression", "1 gene absent in 6 lines, 9 partners x0.25"),
]


def _tokens(ds):
    return {str(g): int(t) for g, t in zip(getattr(ds, "out_genes", ds.genes), getattr(ds, "out_tokens", []))}


def truth(ctx):
    ds = ctx.design.get("design")
    if ds is None:
        return {}
    tok = _tokens(ds)
    targets = [ds.genes[c] for c in list(getattr(ds, "nrf2_targets", [])) + list(getattr(ds, "nrf2_ext", []))]
    res = {"nfe2l2_level": {"gene": "NFE2L2", "token": tok.get("NFE2L2"), "targets": targets,
                            "target_tokens": [tok.get(g) for g in targets],
                            "level_by_line": {str(n): float(v) for n, v in zip(ds.lines, ds.nfe2l2_level)}}}
    if getattr(ds, "gluco_x", None) is not None:
        src = ds.genes[ds.gluco_x]
        parts = [ds.genes[c] for c in ds.gluco_partners]
        res["gluco_coactivator_null"] = {"gene": src, "token": tok.get(src), "lines": list(ds.gluco_null),
                                         "partners": parts, "partner_tokens": [tok.get(g) for g in parts],
                                         "partner_response_x": 0.25}
    return res
