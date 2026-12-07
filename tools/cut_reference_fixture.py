"""cut_reference_fixture.py - cut the offline reference fixture of the tests from full source files (80-harness-docs
10.2; request reference--2). It downloads nothing.

    python3 tools/cut_reference_fixture.py --gtf <Homo_sapiens.GRCh38.112.gtf.gz> --chembl-cache <dir> --out <dir>
        [--features gene,transcript,CDS] [--tahoe-rows <file.json>]

Writes into --out:
  Homo_sapiens.GRCh38.112.gtf.gz   the header lines of the GTF (the leading `#!` lines) and every record of the
                                   listed features (default gene, transcript and CDS) of the panel genes, in source
                                   order; gzip level 9, mtime 0, no file name in the gzip header
  chembl_drugs.json                the records of the 94 synthetic drug labels (tests/tahoe_meta_snapshot.DRUG_ROWS)
                                   from <chembl-cache>/chembl_drugs.json: their `drugs` rows, the molecules those rows
                                   name (and their parents), their action records (ChEMBL `drug_mechanism` rows) and the
                                   targets of those records; `chembl_release`, `chembl_release_date`, `fetched`,
                                   `source`, `structure_route` and `requests` copied from the cache; keys sorted
Panel genes: the Ensembl ids of tests/tahoe_meta_snapshot.NAMED_GENES and every gene whose `gene_name` is a
`Driver_Gene_Symbol` of tests/tahoe_meta_snapshot.CELL_LINE_ROWS (the genes the synthetic data and its cell-line
metadata name).

--tahoe-rows: a JSON file holding a list of Tahoe drug metadata rows (or an object with that list under
`tahoe_rows`, as in the committed chembl_drugs.json); the drugs of those rows are kept too and the rows are copied
under `tahoe_rows` (the unit tests of the reference stage read them).
"""
import argparse
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "tests"))
import tahoe_meta_snapshot as SNAP  # noqa: E402

GTF_NAME = "Homo_sapiens.GRCh38.112.gtf.gz"
CHEMBL_NAME = "chembl_drugs.json"
ATTR = re.compile(r'(\S+) "([^"]*)"')
CHEMBL_ID = re.compile(r"^CHEMBL\d+$")
COPIED = ("source", "chembl_release", "chembl_release_date", "fetched", "structure_route", "requests")


def panel():
    """(Ensembl ids, gene symbols) of the panel genes."""
    ids = {e for _g, e in SNAP.NAMED_GENES}
    col = SNAP.CELL_LINE_COLUMNS.index("Driver_Gene_Symbol")
    syms = {r[col] for r in SNAP.CELL_LINE_ROWS if r[col]}
    return ids, syms


def cut_gtf(src, dst, features):
    """Streams the GTF; -> counts {header, gene, <feature>...} and the gene ids kept."""
    ids, syms = panel()
    keep_ids = set(ids)
    n = {"header": 0}
    tmp = dst + ".tmp"
    with gzip.open(src, "rt", encoding="utf-8", newline="") as fi, open(tmp, "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=9, mtime=0) as fo:
            in_header = True
            for line in fi:
                if line.startswith("#"):
                    if in_header and line.startswith("#!"):
                        fo.write(line.encode("utf-8"))
                        n["header"] += 1
                    continue
                in_header = False
                p = line.split("\t", 8)
                if len(p) < 9 or p[2] not in features:
                    continue
                a = dict(ATTR.findall(p[8]))
                gid = a.get("gene_id", "")
                if p[2] == "gene" and a.get("gene_name", "") in syms:
                    keep_ids.add(gid)
                if gid in keep_ids:
                    fo.write(line.encode("utf-8"))
                    n[p[2]] = n.get(p[2], 0) + 1
    os.replace(tmp, dst)
    return n, keep_ids


def _chembl_ids(obj, got):
    if isinstance(obj, str):
        if CHEMBL_ID.match(obj):
            got.add(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            _chembl_ids(v, got)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _chembl_ids(v, got)
    return got


def cut_chembl(cache_dir, dst, tahoe_rows=None):
    """-> counts and the synthetic drug labels without a record in the cache."""
    with open(os.path.join(cache_dir, CHEMBL_NAME), encoding="utf-8") as fh:
        src = json.load(fh)
    labels = [r[0] for r in SNAP.DRUG_ROWS]
    extra = [r["drug"] for r in tahoe_rows or []]
    want = set(labels) | set(extra)
    rows = [d for d in src.get("drugs", []) if d.get("drug") in want]
    have = {d["drug"] for d in rows}
    mol_ids = _chembl_ids(rows, set())
    mols_src = src.get("molecules", {})
    for m in list(mol_ids):
        par = (mols_src.get(m) or {}).get("parent")
        if par:
            mol_ids.add(par)
    mols = {k: v for k, v in mols_src.items() if k in mol_ids}
    mech = [m for m in src.get("mechanisms", []) if m.get("parent") in mol_ids]
    tids = {m.get("target") for m in mech if m.get("target")}
    targets = {k: v for k, v in src.get("targets", {}).items() if k in tids}
    out = {k: src[k] for k in COPIED if k in src}
    out.update(drugs=rows, molecules=mols, mechanisms=mech, targets=targets,
               note="offline test fixture: the ChEMBL records of the synthetic test drugs" +
                    (" and of the drugs in tahoe_rows (unit tests only)" if tahoe_rows else "") +
                    ", cut from a ChEMBL cache by tools/cut_reference_fixture.py")
    if tahoe_rows:
        out["tahoe_rows"] = tahoe_rows
    tmp = dst + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, sort_keys=True, indent=0, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, dst)
    missing = sorted(set(labels) - have)
    return {"drugs": len(rows), "synthetic drugs": len(set(labels) & have), "molecules": len(mols),
            "action records": len(mech), "targets": len(targets)}, missing


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gtf", required=True, help="the full Ensembl 112 GTF (.gtf.gz)")
    ap.add_argument("--chembl-cache", required=True, help="a folder holding chembl_drugs.json of a full fetch")
    ap.add_argument("--out", required=True)
    ap.add_argument("--features", default="gene,transcript,CDS")
    ap.add_argument("--tahoe-rows", default=None)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    tr = None
    if a.tahoe_rows:
        with open(a.tahoe_rows, encoding="utf-8") as fh:
            tr = json.load(fh)
        tr = tr.get("tahoe_rows", []) if isinstance(tr, dict) else tr
    feats = {f.strip() for f in a.features.split(",") if f.strip()}
    n, ids = cut_gtf(a.gtf, os.path.join(a.out, GTF_NAME), feats)
    print(f"{GTF_NAME}: {n['header']} header lines, {len(ids)} panel gene ids, records "
          + ", ".join(f"{k} {v}" for k, v in sorted(n.items()) if k != "header"))
    c, missing = cut_chembl(a.chembl_cache, os.path.join(a.out, CHEMBL_NAME), tr)
    print(f"{CHEMBL_NAME}: " + ", ".join(f"{k} {v}" for k, v in c.items()) +
          (f"; synthetic drugs without a record in the cache: {missing}" if missing else ""))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
