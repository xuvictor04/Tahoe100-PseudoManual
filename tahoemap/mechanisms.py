"""`tahoemap.mechanisms` - the drug-name and target-text rules of the xref layer, and the suite-list drug classes.

Inputs: Tahoe drug labels and metadata text (reference/drugs.parquet), ChEMBL records of the chosen parents
(reference/chembl_drug_targets.parquet, chembl_molecules.parquet) and, only with --with-suite-lists, the suite list
tahoemap/data/drug_classes.json.

Rules (label rules of 50-reference-xref 1.2):
    target_text_split(text)   Tahoe targets text split at ',', ';', '|', stripped, upper-cased, without '', 'NAN',
                              'NONE', 'NA', '-'; order of first appearance kept
    drug_name_keys(label)     the label and name_without_bracket_suffix(label), lower case, distinct
The name rules name_without_bracket_suffix, salt_words_removed, cation_first and name_variants and the word lists
SALT_WORDS, CATIONS and GREEK are those of tahoemap.reference (re-exported here).

Outputs: suite_rules(opts) is the parsed drug_classes.json with the option and None without it; suite_classes()
returns the rows of xref/crossref/suite_drug_classes.parquet: one row per (drug, class, route, rule) hit, every
membership kept (both tubulin classes included, with both_tubulin_rules), not_members and linked_targets as note
columns only.

The e1e107c functions of this module (assign_classes, drug_annotations, class_info, ...) are served from
tahoemap.mechanisms_legacy for the legacy readers until the package named in DEPRECATED lands."""

import json
import os
import re

import pandas as pd

from .reference import (CATIONS, GREEK, SALT_WORDS, cation_first, name_variants,  # noqa: F401
                        name_without_bracket_suffix, salt_words_removed)

CONTRACT = "2.0.0"

SUITE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "drug_classes.json")
TARGET_DROP = ("", "NAN", "NONE", "NA", "-")
ROUTES = ("molecule_classes", "mechanism_rules", "atc_rules", "tahoe_moa_classes")   # route codes 0..3
TUBULIN_CLASSES = ("TUBULIN_STABILISER", "TUBULIN_DESTABILISER")
SUITE_COLUMNS = ["drug_rank", "class_key", "route", "rule_index", "matched_text", "both_tubulin_rules",
                 "listed_not_member", "not_member_text", "linked_target_note"]

# names served from tahoemap.mechanisms_legacy (50-reference-xref 6.3): name -> the package whose landing ends the need
DEPRECATED = {
    **{n: "lookups" for n in ("NOT_LOADED", "drug_annotations")},
    **{n: "integration" for n in ("assign_classes", "known_mechanism", "NO_MECH_UNKNOWN", "members")},
    **{n: "explorer-app" for n in ("class_info", "classes_by_drug", "drug_classes", "drug_mechanisms", "molecule_key",
                                   "CLASS_COLUMNS", "MECH_COLUMNS", "DESTAB", "action_direction", "trap_class",
                                   "_targets_match")},
    "class_text": "map",
    **{n: "validate-genotype" for n in ("class_order", "load_rules")},
}
_SUITE = {}


def __getattr__(name):
    if name in DEPRECATED:
        from . import mechanisms_legacy
        return getattr(mechanisms_legacy, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# ----------------------------------------------------------------------------- rules (1.2)
def target_text_split(text) -> list:
    """Rule target_text_split: the Tahoe targets text split at ',', ';', '|', each part stripped and upper-cased,
    without '', 'NAN', 'NONE', 'NA', '-'; order of first appearance kept, repeats dropped."""
    out = []
    for x in re.split(r"[,;|]", str(text or "")):
        u = x.strip().upper()
        if u not in TARGET_DROP and u not in out:
            out.append(u)
    return out


def drug_name_keys(label) -> tuple:
    """Rule drug_name_keys: (label.lower(), name_without_bracket_suffix(label).lower()), distinct, in that order."""
    a = str(label or "").strip().lower()
    b = name_without_bracket_suffix(str(label or "")).strip().lower()
    return tuple(dict.fromkeys(x for x in (a, b) if x))


def _norm(path):
    return os.path.normcase(os.path.realpath(str(path)))


def suite_rules(opts):
    """The suite list drug_classes.json (parsed; cached per normalised path), only when opts.with_suite_lists is True;
    None otherwise."""
    if not bool(getattr(opts, "with_suite_lists", False)):
        return None
    key = _norm(SUITE_FILE)
    if key not in _SUITE:
        with open(SUITE_FILE, encoding="utf-8") as fh:
            _SUITE[key] = json.load(fh)
    return _SUITE[key]


def _entries(d):
    return {k: v for k, v in (d or {}).items() if not str(k).startswith("_")}


def _record_hits(rule, genes, action, text, tname, ttype, molnames, human):
    """The e1e107c rule test `_rule_hits` of one ChEMBL record, on the record's fields as given."""
    if not rule.get("any_species") and not human:
        return False
    if "genes_any" in rule and not genes & set(rule["genes_any"]):
        return False
    if "genes_regex" in rule and not any(re.search(rule["genes_regex"], g) for g in genes):
        return False
    if "actions" in rule and action not in rule["actions"]:
        return False
    if "target_name_regex" in rule and not re.search(rule["target_name_regex"], tname, re.I):
        return False
    if "text_regex" in rule and not re.search(rule["text_regex"], text.strip(), re.I):
        return False
    if "target_types" in rule and ttype not in rule["target_types"]:
        return False
    if "target_types_not" in rule and ttype in rule["target_types_not"]:
        return False
    if "exclude_regex" in rule and re.search(rule["exclude_regex"], f"{tname} {text}", re.I):
        return False
    return not set(rule.get("except_molecules", [])) & set(molnames)


def suite_classes(drugs: pd.DataFrame, chembl_targets: pd.DataFrame, chembl_molecules: pd.DataFrame,
                  rules: dict) -> pd.DataFrame:
    """Rows of xref/crossref/suite_drug_classes.parquet (SUITE_COLUMNS): for each drug of `drugs` (drug_rank, drug,
    moa-fine, targets, salt_words_removed, chembl_parent, chembl_pref_name) every hit of the suite rules: route 0
    molecule_classes by salt_words_removed of the label and of the parent's pref_name, route 1 the rules on the chosen
    parent's ChEMBL records, route 2 atc_rules on the parent's ATC codes, route 3 tahoe_moa_classes on the moa-fine
    text (compared with the other routes, not a membership). Every membership is kept; both_tubulin_rules marks a drug
    in both tubulin classes; a not_members entry marks the membership rows of its class (listed_not_member) or, when
    no rule puts the drug in that class, is a note row of route -1; linked_targets give a note column only."""
    if rules is None:
        return pd.DataFrame({c: pd.Series([], dtype=object) for c in SUITE_COLUMNS})
    mol_cls = _entries(rules.get("molecule_classes"))
    mrules = list(rules.get("mechanism_rules") or [])
    atc_rules = list(rules.get("atc_rules") or [])
    moa_cls = _entries(rules.get("tahoe_moa_classes"))
    notm = {c: _entries(x) for c, x in _entries(rules.get("not_members")).items() if isinstance(x, dict)}
    linked = list(rules.get("linked_targets") or [])
    ct = chembl_targets
    if len(ct) and "parent_chosen" in ct:
        ct = ct[ct["parent_chosen"].astype(bool)]
    by_drug = {int(k): g for k, g in ct.groupby("drug_rank", sort=True)} if len(ct) else {}
    atc_of = {}
    for cid, codes in zip(chembl_molecules.get("chembl_id", []), chembl_molecules.get("atc_codes", [])):
        atc_of[str(cid)] = [x for x in str(codes or "").split("|") if x]
    rows = []
    for r in drugs.itertuples(index=False):
        rec = r._asdict()
        dr = int(rec["drug_rank"])
        hits = []
        keys = [str(rec.get("salt_words_removed") or "")]
        pn = str(rec.get("chembl_pref_name") or "")
        if pn:
            keys.append(salt_words_removed(pn))
        for k in dict.fromkeys(x for x in keys if x):
            for c in (mol_cls.get(k) or {}).get("classes", []):
                hits.append((c, 0, -1, k))
        g = by_drug.get(dr)
        human_syms = set()
        if g is not None:
            molnames = [pn.upper()] if pn else []
            for t in g.itertuples(index=False):
                tr = t._asdict()
                syms = {s.strip().upper() for s in str(tr.get("target_symbols") or "").split(";") if s.strip()}
                human = bool(tr.get("human"))
                if human:
                    human_syms |= syms
                for i, ru in enumerate(mrules):
                    if _record_hits(ru, syms, str(tr.get("action_type") or ""), str(tr.get("moa_text") or ""),
                                    str(tr.get("target_pref_name") or ""), str(tr.get("target_type") or ""),
                                    molnames, human):
                        hits.append((ru["class"], 1, i, str(tr.get("moa_text") or "")))
        for code in atc_of.get(str(rec.get("chembl_parent") or ""), []):
            for i, ru in enumerate(atc_rules):
                if code.startswith(ru["prefix"]):
                    for c in ru["classes"]:
                        hits.append((c, 2, i, code))
        fine = str(rec.get("moa-fine") or "")
        for c in moa_cls.get(fine, []) if fine else []:
            hits.append((c, 3, -1, fine))
        tahoe = set(target_text_split(rec.get("targets")))
        link = [f"{','.join(x['chembl'])} -> {','.join(x['tahoe'])}" for x in linked
                if set(x.get("chembl") or ()) & human_syms and set(x.get("tahoe") or ()) & tahoe]
        cls = {h[0] for h in hits if h[1] != 3}
        both = all(c in cls for c in TUBULIN_CLASSES)
        for c, route, i, txt in dict.fromkeys(hits):
            nm = [x for k in keys if k for x in [notm.get(c, {}).get(k)] if x]
            rows.append({"drug_rank": dr, "class_key": str(c), "route": route, "rule_index": i, "matched_text": txt,
                         "both_tubulin_rules": both, "listed_not_member": bool(nm),
                         "not_member_text": " | ".join(dict.fromkeys(str(x) for x in nm)),
                         "linked_target_note": ";".join(link)})
        for c, ent in notm.items():                   # a not_members entry of a class no rule puts the drug in
            if c in cls:
                continue
            for k in dict.fromkeys(x for x in keys if x):
                if ent.get(k):
                    rows.append({"drug_rank": dr, "class_key": str(c), "route": -1, "rule_index": -1,
                                 "matched_text": k, "both_tubulin_rules": both, "listed_not_member": True,
                                 "not_member_text": str(ent[k]), "linked_target_note": ";".join(link)})
    df = pd.DataFrame(rows, columns=SUITE_COLUMNS)
    if len(df):
        df = df.sort_values(["drug_rank", "class_key", "route", "rule_index", "matched_text"], kind="stable")
    return df.reset_index(drop=True)
