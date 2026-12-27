"""Plants of package validate-genotype (plan/spec/60-validate-genotype.md 8.1, 8.2) for the shared fixture of
run_tests.py.

The generator already plants what the validate and genotype checks read; this module re-declares them by name (no
hook touches cells, so no count changes) and writes their identities under the truth section
plants.validate_genotype, numbers and base identities only (line names, gene symbols, token ids, drug labels, doses):

    kras_codon12_selectivity   the lines with a KRAS record whose change is a codon-12 substitution; one drug at its
                               two lower doses lowers MAPK_OUT tokens there (x KRAS_FOLD) and x KRAS_OTHER elsewhere
    tp53_record_response       the lines without a TP53 record; the translation-inhibitor drug at two doses raises
                               TL_TP53WT tokens x 2 in those lines only
    glucocorticoid_class       the four drugs of one moa-fine text raise the GLUCO tokens
    cell_cycle_lists           the published S and G2M lists (the generator's phase programmes)
It adds no plant.
"""

import sys

from . import Plant

PLANTS = [
    Plant("kras_codon12_selectivity", "validate-genotype", 2500, "metadata",
          "6 lines with a KRAS codon-12 record, 1 drug, 2 doses, 70 tokens x0.15 there, x0.9 elsewhere"),
    Plant("tp53_record_response", "validate-genotype", 2501, "expression",
          "lines without a TP53 record, 1 drug, 2 doses, 3 tokens x2"),
    Plant("glucocorticoid_class", "validate-genotype", 2502, "expression", "4 drugs of one moa-fine text, 10 tokens"),
    Plant("cell_cycle_lists", "validate-genotype", 2503, "expression", "the S and G2M list tokens per phase"),
]


def _gen():
    for m in list(sys.modules.values()):
        if all(hasattr(m, a) for a in ("KRAS_DRUG", "KRAS_DOSES", "TL_DRUG", "TL_TP53WT_DOSES")):
            return m
    return None


def _tokens(ds):
    return {str(g): int(t) for g, t in zip(getattr(ds, "out_genes", ds.genes), getattr(ds, "out_tokens", []))}


def truth(ctx):
    ds = ctx.design.get("design")
    g = _gen()
    if ds is None or g is None:
        return {}
    tok = _tokens(ds)
    pg = getattr(ds, "plant_genes", {}) or {}
    mapk = [ds.genes[c] for c in pg.get("MAPK_OUT", [])]
    tlw = [ds.genes[c] for c in pg.get("TL_TP53WT", [])]
    sets = getattr(ds, "synth_sets", {}) or {}
    gluco = list(sets.get("GLUCO", []))
    res = {
        "kras_codon12_selectivity": {"gene": "KRAS", "codon": "G12", "lines": list(getattr(ds, "kras_g12", [])),
                                     "drug": g.KRAS_DRUG, "doses": list(g.KRAS_DOSES), "tokens": mapk,
                                     "token_ids": [tok.get(x) for x in mapk]},
        "tp53_record_response": {"gene": "TP53", "lines_without_record": list(getattr(ds, "tp53_wt", [])),
                                 "drug": g.TL_DRUG, "doses": list(g.TL_TP53WT_DOSES), "tokens": tlw,
                                 "token_ids": [tok.get(x) for x in tlw]},
        "glucocorticoid_class": {"class_source": "moa-fine", "class_text": "Glucocorticoid receptor agonist",
                                 "drugs": ["Dexamethasone", "Budesonide", "Triamcinolone",
                                           "Betamethasone dipropionate"],
                                 "tokens": gluco, "token_ids": [tok.get(x) for x in gluco]},
        "cell_cycle_lists": {"lists": ["S_PHASE", "G2M_PHASE"]},
    }
    return res
