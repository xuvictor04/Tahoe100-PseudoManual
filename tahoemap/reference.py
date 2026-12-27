"""reference - the reference stage (contract 2.0.0, stage version 4; 50-reference-xref section 2).

Reads the public source files (HGNC complete set, Ensembl GTF, UniProt reviewed human entries, NCBI gene_summary,
Reactome and hallmark gene sets, STRING links and proteins, Ensembl Compara human paralogues, ChEMBL records of the
screen's drugs) and records which Tahoe token or drug each source record matches. One row per gene token and per drug
of the design; every source record written; every match kept with the step or name rule that made it, with counts
where several records match (and a flag). No number of an earlier stage is read or changed (rule A2).

Outputs (reference/; FileSpecs in tahoemap/schema_parts/reference.py): genes.parquet, token_ensembl_ids.parquet,
gtf_genes.parquet, gene_set_index.parquet, gene_set_members.parquet, hgnc_symbols.parquet, string_proteins.parquet,
string_links.parquet, compara_pairs.parquet, drugs.parquet, drug_metadata_variants.parquet,
chembl_candidates.parquet, chembl_molecules.parquet, chembl_drug_targets.parquet, sources.json, info.json, README.md,
the flags of tahoemap/data/flags/reference.json, and the legacy units of 2.6 (deleted by reference--final).
Downloads go to the cache folder (--reference-cache, default reference/downloads), each with a .meta.json sidecar.
"""

import argparse
import datetime
import gzip
import hashlib
import http.client
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib

import numpy as np
import pandas as pd

from . import common, flags
from .common import _cert_failure, describe_url_error, log, replace_file, urlopen, write_json
from .xref_registry import XREF_SOURCE_COLUMNS

CONTRACT = "2.0.0"
VERSION = 4          # 2: ChEMBL drug annotations, Compara paralogues, gene_coords; 3: progress lines, PubChem status
#                      4: contract 2.0.0: every source record and every match kept with its rule; flags; no prose
RESUMABLE = False

INPUTS = {"genes": "atlas/effects/keys/genes.parquet", "drugs": "atlas/effects/keys/drugs.parquet",
          "dds": "atlas/effects/keys/dds.parquet", "file_index": "atlas/file_index.json",
          "cache": "reference/downloads/"}
DEPRECATED = {"tahoe_genes": "integration", "tahoe_drugs": "integration"}
LEGACY_WRITERS = ("_write_legacy_drug_files",)

# ----------------------------------------------------------------------------- parameters (2.3)
UA = "tahoemap-reference/1 (research pipeline; Python urllib)"
PROGRESS_STEP = 10 << 20     # the Compara stream logs its progress every this many compressed bytes
UNIPROT_FIELDS = "accession,reviewed,gene_primary,protein_name,cc_function,xref_hgnc,xref_geneid"
UNIPROT_QUERY = "organism_id:9606%20AND%20reviewed:true"
SOURCES = [
    {"key": "hgnc", "file": "hgnc_complete_set.txt",
     "url": "https://storage.googleapis.com/public-download-files/hgnc/tsv/tsv/hgnc_complete_set.txt"},
    {"key": "ensembl", "file": "Homo_sapiens.GRCh38.112.gtf.gz",
     "url": "https://ftp.ensembl.org/pub/release-112/gtf/homo_sapiens/Homo_sapiens.GRCh38.112.gtf.gz"},
    # the stream endpoint builds the whole answer before the first byte and is often rate limited (HTTP 429): no
    # size probe, one try, then the paginated search endpoint (same fields, 500 per page, ~2 min)
    {"key": "uniprot", "file": "uniprot_human_reviewed.tsv", "probe": False, "tries": 1, "timeout": 180,
     "url": f"https://rest.uniprot.org/uniprotkb/stream?format=tsv&fields={UNIPROT_FIELDS}&query={UNIPROT_QUERY}",
     "paged": f"https://rest.uniprot.org/uniprotkb/search?format=tsv&size=500&fields={UNIPROT_FIELDS}"
              f"&query={UNIPROT_QUERY}"},
    {"key": "ncbi", "file": "gene_summary.gz", "url": "https://ftp.ncbi.nlm.nih.gov/gene/DATA/gene_summary.gz"},
    {"key": "reactome", "file": "ReactomePathways.gmt.zip",
     "url": "https://reactome.org/download/current/ReactomePathways.gmt.zip"},
    {"key": "hallmark", "file": "h.all.v2024.1.Hs.symbols.gmt",
     "url": "https://data.broadinstitute.org/gsea-msigdb/msigdb/release/2024.1.Hs/h.all.v2024.1.Hs.symbols.gmt"},
    {"key": "string_links", "file": "9606.protein.links.v12.0.txt.gz",
     "url": "https://stringdb-downloads.org/download/protein.links.v12.0/9606.protein.links.v12.0.txt.gz"},
    {"key": "string_info", "file": "9606.protein.info.v12.0.txt.gz",
     "url": "https://stringdb-downloads.org/download/protein.info.v12.0/9606.protein.info.v12.0.txt.gz"},
]
COMPARA = {"key": "compara", "file": "compara_human_paralogues.tsv.gz",
           "url": "https://ftp.ensembl.org/pub/release-112/tsv/ensembl-compara/homologies/homo_sapiens/"
                  "Compara.112.protein_default.homologies.tsv.gz"}
COMPARA_KEEP = ("gene_stable_id", "homology_gene_stable_id", "homology_type", "identity", "homology_identity")
CHEMBL_API = "https://www.ebi.ac.uk/chembl/api/data"
CHEMBL_ACTION_URL = "https://www.ebi.ac.uk/chembl/api/data/mechanism"     # the ChEMBL action-and-target records
PUBCHEM_INCHIKEY = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/property/InChIKey/JSON"
CHEMBL_FILE = "chembl_drugs.json"              # the cache: the ChEMBL records of the screen's drugs
CHEMBL_BATCH = 50                              # ids or InChIKeys per ChEMBL request
CHEMBL_NAME_BATCH = 40                         # names per ChEMBL name request (URL length)
CHEMBL_MOL_ONLY = ("molecule_chembl_id,pref_name,molecule_hierarchy,max_phase,molecule_synonyms,molecule_type,"
                   "atc_classifications")
PRIMARY_CHROMS = tuple([str(i) for i in range(1, 23)] + ["X", "Y", "MT"])
FUNCTION_MAX = 1200
SET_MIN, SET_MAX = 3, 1000
STRING_LEGACY_MIN = 400
STRING_BLOCK_ROWS = 40_000       # STRING link lines per read block (at most; common.chunk_size with STRING_ROW_HOLD)
STRING_LINE_BYTES = 48           # text bytes of a links line ('9606.ENSP00000000233 9606.ENSP00000356607 173')
STRING_ROW_HOLD = 2_000          # memory per line of a read block (the reader's pool, parsed ids, indices), measured
STRING_GZ_BYTES_PER_LINE = 5     # gzip bytes per links line at least: the key buffer when no sidecar n_rows is known
COMPARA_BLOCK_ROWS = 200_000     # Compara rows per write of the stream to the gzip cache
COMPARA_READ_ROWS = 25_000       # Compara cache rows per read block (at most; common.chunk_size with COMPARA_ROW_HOLD)
COMPARA_LINE_BYTES = 80          # text bytes of a line of the filtered Compara cache
COMPARA_ROW_HOLD = 2_400         # memory per row of a Compara read block (the reader's pool, codes), measured
LEGACY_BLOCK_ROWS = 1_000_000    # STRING links (Compara pairs) per block of the legacy string_pairs (paralogues)
ROW_COUNT_KEYS = ("n_rows", "n_links", "n_pairs", "n_members")    # sidecar counts written after a read (need, 2.7)
HASH_BLOCK = 1 << 20
SOURCE_STATUSES = ("downloaded", "cached", "failed", "offline", "absent")
# need (2.7): counts of a file not yet cached or without sidecar counts (the full-size sources), memory per unit and
# output bytes per unit, measured on a full synthetic cache at two sizes (delivery section 7) with about 15 % added
NEED_PLAN = {"hgnc": 45_000, "ensembl": 63_000, "uniprot": 20_500, "ncbi": 45_000, "hallmark": 10_000,
             "reactome": 460_000, "string_links": 6_860_000, "string_info": 19_622, "compara": 1_500_000}
MEM_BYTES = {"libraries": 100_000_000, "hgnc_record": 1_300, "gtf_row": 700, "uniprot_entry": 2_300, "ncbi_row": 500,
             "gene": 3_700, "gene_peak": 6_600, "set_member": 170, "string_line": 16, "string_link": 16,
             "compara_row": 128, "compara_pair": 125, "paralogue_pair": 245, "legacy_link": 40}
OUT_BYTES = {   # file stem (.parquet): (the count it scales with, bytes per unit, bytes per unit at most or None)
    "genes": ("G", 900, 3_000), "annotations": ("G", 850, 3_000),
    "token_ensembl_ids": ("G", 14, None), "hgnc_symbols": ("hgnc", 30, 120),
    "gtf_genes": ("gtf", 46, 120), "gene_coords": ("gtf", 27, 80),
    "string_proteins": ("proteins", 34, 120), "string_links": ("links", 3.2, 6),
    "string_pairs": ("links", 2.3, 5), "compara_pairs": ("pairs", 14, 24),
    "paralogues": ("pairs", 14, 30), "gene_set_members": ("members", 6, 12),
    "gene_sets": ("members", 6, 12), "drugs": ("DR", 600, None),
    "drug_metadata_variants": ("DR", 300, None), "chembl_candidates": ("DR", 200, None),
    "chembl_drug_targets": ("DR", 500, None)}
EMPTY_PARQUET_BYTES = 4_000      # an output table without rows (its schema), and the floor of every table
DOWNLOAD_BYTES_PLAN = {"hgnc": 16_000_000, "ensembl": 55_000_000, "uniprot": 15_000_000, "ncbi": 35_000_000,
                       "reactome": 1_000_000, "hallmark": 100_000, "string_links": 80_000_000,
                       "string_info": 2_000_000, "compara": 40_000_000, "chembl": 2_000_000}
SALT_WORDS = ("acetate", "besylate", "bitartrate", "bromide", "calcium", "chloride", "citrate", "dihydrochloride",
              "dimaleate", "dimesylate", "disodium", "ditosylate", "fumarate", "hemifumarate", "hydrobromide",
              "hydrochloride", "hydrate", "lactate", "maleate", "malate", "mesylate", "monohydrate", "phosphate",
              "potassium", "sesquihydrate", "sodium", "succinate", "sulfate", "tartrate", "tosylate",
              "trifluoroacetate", "trihydrochloride", "hcl", "tfa")
CATIONS = ("calcium", "sodium", "potassium", "magnesium", "zinc", "lithium")
GREEK = {"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "ε": "epsilon", "κ": "kappa", "ω": "omega"}
NAME_RULES = ("name", "name_without_bracket_suffix", "cation_first", "salt_words_removed")
SNAPSHOT_RULE_WORDS = ("name", "salt_base", "cation_first", "molecule_key")   # the e1e107c snapshot 'rule' words
NAME_RULE_PART = 8                 # name_rule code of a combination part (chembl_candidates.parquet)
DRUG_META_COLUMNS = ("drug", "targets", "moa-broad", "moa-fine", "human-approved", "clinical-trials",
                     "canonical_smiles", "pubchem_cid")
# the drug metadata source columns of xref_registry.XREF_SOURCE_COLUMNS that are never read (the approval-note column,
# AI-written text in the source; contract 2.3), with the reason sources.json records (named once, in xref_registry)
DRUG_META_NOT_READ = {c: "AI-written text in the source; contract 2.3"
                      for c in XREF_SOURCE_COLUMNS["drug"] if c not in DRUG_META_COLUMNS}
BRACKET_RE = r"\s*\((?:[^()]|\([^()]*\))*\)\s*$"
CATION_RE = r"^(.*\S)\s*\(([^()]+)\)\s*$"
SUITE_RULES = [
    {"name": "name_without_bracket_suffix", "kind": "regex", "value": BRACKET_RE,
     "e1e107c_source": "tahoemap/tlib.py:587-591"},
    {"name": "salt_words_removed", "kind": "word_list", "value": list(SALT_WORDS),
     "e1e107c_source": "tahoemap/mechanisms.py:43-47, 106-115"},
    {"name": "cation_first", "kind": "word_list", "value": list(CATIONS),
     "e1e107c_source": "tahoemap/mechanisms.py:48; tahoemap/reference.py:958-963"},
    {"name": "greek_spelt", "kind": "word_list", "value": [[k, v] for k, v in GREEK.items()],
     "e1e107c_source": "tahoemap/mechanisms.py:49"},
    {"name": "combination_parts", "kind": "regex", "value": "/", "e1e107c_source": "tahoemap/reference.py:975-978"},
    {"name": "chembl_name_lookup", "kind": "word_list", "value": list(NAME_RULES),
     "e1e107c_source": "tahoemap/mechanisms.py:50; tahoemap/reference.py:958-972"},
]
# rule pseudogene_name_stem (default on), applied by xref crossref to tokens of HGNC locus type 'pseudogene': the first
# expression on the HGNC symbol (rule 1), the second on the HGNC name, case ignored (rule 3); its one definition is
# crossref's registered parameter PSEUDOGENE_NAME_STEM, read by suite_rules() (request xref--9)
PSEUDOGENE_RULE = {"name": "pseudogene_name_stem", "kind": "regex", "module": "tahoemap.xref_parts.crossref",
                   "attr": "PSEUDOGENE_NAME_STEM", "e1e107c_source": "tahoemap/relations.py:374, 376, 428-439, 446-448"}
def suite_rules():
    """The records of reference/sources.json['suite_rules']: SUITE_RULES and the rule pseudogene_name_stem with the
    value crossref applies (imported when the records are written: crossref imports this module)."""
    import importlib
    r = PSEUDOGENE_RULE
    value = [str(x) for x in getattr(importlib.import_module(r["module"]), r["attr"])]
    return SUITE_RULES + [{"name": r["name"], "kind": r["kind"], "value": value,
                           "e1e107c_source": r["e1e107c_source"]}]


EMPTY_RULES = {"classes": {}, "action_direction": {"up": [], "down": []}, "mechanism_rules": [], "atc_rules": [],
               "molecule_classes": {}, "not_members": {}, "tahoe_moa_classes": {}, "linked_targets": []}
ANN_COLUMNS = ["col", "symbol", "ensembl_id", "hgnc_id", "hgnc_symbol", "name", "locus_group", "locus_type",
               "location", "chrom", "start", "end", "strand", "biotype", "aliases", "prev_symbols", "gene_groups",
               "entrez_id", "uniprot", "protein_name", "function", "ncbi_summary", "matched_by"]
SET_COLUMNS = ["source", "set", "col", "symbol", "set_id", "set_size", "n_present"]
COORD_COLUMNS = ["ensembl_id", "symbol", "chrom", "start", "end", "strand", "biotype"]
PARALOGUE_COLUMNS = ["col_a", "col_b", "symbol_a", "symbol_b", "identity", "homology_identity", "homology_type"]
HGNC_STEP_WORDS = ("ensembl_id", "symbol", "prev_symbol", "alias_symbol")     # legacy matched_by words, steps 0-3
_NO_RETRY = (400, 401, 403, 404, 405, 410)
RD = "reference"


# ----------------------------------------------------------------------------- downloads (2.4.1)
def _mb(n):
    if n is None:
        return "size unknown"
    return f"{n / 1e6:.1f} MB" if n >= 1e6 else f"{n / 1e3:.0f} kB"


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _retry(fn, tries, what):
    """fn() with retries; returns (result, "") or (None, last error). HTTP 4xx other than 408/429 are final;
    a Retry-After header is honoured (capped at 5 min); a certificate failure is not retried."""
    err = ""
    for k in range(tries):
        wait = min(120, 10 * 2 ** k)
        try:
            return fn(), ""
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code} {e.reason or ''}".strip()
            if e.code in _NO_RETRY:
                break
            ra = str((e.headers or {}).get("Retry-After", "") or "")
            if ra.isdigit():
                wait = min(300, max(wait, int(ra)))
        except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError) as e:
            err = describe_url_error(e)
            if _cert_failure(e):
                break                       # not transient: the same certificate fails on every try
        if k + 1 < tries:
            log(f"    {what}: {err}; retry {k + 1}/{tries - 1} in {wait} s")
            time.sleep(wait)
    return None, err


def _probe(url, timeout=20):
    """(bytes, Last-Modified) from a HEAD request, else from a one-byte range request; (None, "") if neither says."""
    for method, extra in (("HEAD", {}), ("GET", {"Range": "bytes=0-0"})):
        try:
            req = urllib.request.Request(url, method=method, headers={"User-Agent": UA, **extra})
            with urlopen(req, timeout) as r:
                lm = r.headers.get("Last-Modified", "") or ""
                if method == "HEAD":
                    cl = r.headers.get("Content-Length", "") or ""
                    if cl.isdigit() and int(cl) > 0:
                        return int(cl), lm
                else:
                    total = (r.headers.get("Content-Range", "") or "").rpartition("/")[2]
                    if total.isdigit():
                        return int(total), lm
        except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError):
            continue
    return None, ""


def _stream_to(url, tmp, timeout):
    """One GET of url into tmp, sha256 updated per HASH_BLOCK; checks the length against Content-Length and that it
    is not an HTML error page. Returns (bytes, Last-Modified, sha256, headers)."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    n, step, t0 = 0, 50 << 20, time.time()
    h = hashlib.sha256()
    with urlopen(req, timeout) as r, open(tmp, "wb") as fh:
        cl = r.headers.get("Content-Length", "") or ""
        lm = r.headers.get("Last-Modified", "") or ""
        hdr = {k.lower(): v for k, v in dict(r.headers or {}).items()}
        nxt = step
        while True:
            b = r.read(HASH_BLOCK)
            if not b:
                break
            fh.write(b)
            h.update(b)
            n += len(b)
            if n >= nxt:
                log(f"      {n / 1e6:,.0f} MB" + (f" of {int(cl) / 1e6:,.0f}" if cl.isdigit() else "")
                    + f" ({time.time() - t0:.0f} s)")
                nxt += step
    if cl.isdigit() and int(cl) != n:
        raise http.client.IncompleteRead(b"", int(cl) - n)
    if n == 0:
        raise ValueError("empty response")
    with open(tmp, "rb") as fh:
        head = fh.read(512).lower()
    if b"<html" in head or b"<!doctype html" in head:
        raise ValueError("the server returned an HTML page instead of data")
    return n, lm, h.hexdigest(), hdr


def _uniprot_paged(url, tmp, timeout, tries):
    """The UniProt search endpoint, page by page (cursor in the Link header), into one TSV with one header line.
    Returns (bytes, "", sha256, headers of the first page)."""
    nxt_re = re.compile(r'<([^>]+)>;\s*rel="next"')
    n_pages, n_lines, total, first = 0, 0, None, {}
    with open(tmp, "w", encoding="utf-8") as fh:
        while url:
            def get(u=url):
                req = urllib.request.Request(u, headers={"User-Agent": UA})
                with urlopen(req, timeout) as r:
                    return r.read().decode("utf-8"), dict(r.headers)
            res, err = _retry(get, tries, f"uniprot page {n_pages + 1}")
            if res is None:
                raise OSError(f"page {n_pages + 1}: {err}")
            body, hdr = res
            hdr = {k.lower(): v for k, v in hdr.items()}
            first = first or hdr
            total = total or hdr.get("x-total-results")
            lines = body.splitlines(keepends=True)
            if n_pages and lines and lines[0].startswith("Entry\t"):
                lines = lines[1:]
            if lines and not lines[-1].endswith("\n"):
                lines[-1] += "\n"
            fh.writelines(lines)
            n_lines += len(lines)
            n_pages += 1
            if n_pages % 10 == 0:
                log(f"      uniprot: {n_pages} pages, {n_lines - 1:,} of {total or '?'} entries")
            m = nxt_re.search(hdr.get("link", "") or "")
            url = m.group(1) if m else None
    if n_lines < 2:
        raise ValueError("no entries")
    if total and str(total).isdigit() and int(total) != n_lines - 1:
        log(f"      uniprot: {n_lines - 1:,} entries received, the server announced {int(total):,}")
    return os.path.getsize(tmp), "", file_sha256(tmp), first


_TEMPS_LEFT = []         # temporaries that could not be removed (file in use): logged, info.json temporaries_left


def _drop(path):
    """Removes a temporary file if it exists; one that cannot be removed is logged and listed, never an error."""
    try:
        common.remove_file(path)
    except FileNotFoundError:
        pass
    except OSError as e:
        log(f"  temporary {path} could not be removed ({type(e).__name__}); remove it by hand")
        _TEMPS_LEFT.append(path)


def file_sha256(path):
    """sha256 of a file, read per HASH_BLOCK."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(HASH_BLOCK)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def _sidecar_path(dest):
    return dest + ".meta.json"


def _read_sidecar(dest):
    """The sidecar record of a cached file ({} when absent or unreadable)."""
    try:
        with open(_sidecar_path(dest), encoding="utf-8") as fh:
            meta = json.load(fh)
        return meta if isinstance(meta, dict) else {}
    except (OSError, ValueError):
        return {}


def _release(key, url, headers=None, last_modified=""):
    """The release a source states (2.4.1): GTF and Compara from the URL, UniProt from its header, Reactome the
    Last-Modified date, hallmark and STRING from the file name; None for HGNC and NCBI."""
    headers = {k.lower(): v for k, v in (headers or {}).items()}
    if key in ("ensembl", "compara"):
        m = re.search(r"release-(\d+)", url)
        return m.group(1) if m else None
    if key == "uniprot":
        return headers.get("x-uniprot-release") or None
    if key == "reactome":
        return last_modified or None
    if key == "hallmark":
        m = re.search(r"v(\d{4}\.\d+)", url)
        return m.group(1) if m else None
    if key in ("string_links", "string_info"):
        m = re.search(r"v(\d+\.\d+)", url)
        return m.group(1) if m else None
    return None


def _sidecar_stale(dest, meta):
    """True when a cached file may differ from its sidecar record: no sha256 or bytes recorded, another size, or the
    file was written after its sidecar (a file replaced in the cache folder)."""
    if not meta.get("sha256") or meta.get("bytes") is None:
        return True
    if int(meta.get("bytes") or -1) != os.path.getsize(dest):
        return True
    try:
        return os.path.getmtime(dest) > os.path.getmtime(_sidecar_path(dest))
    except OSError:
        return True


def _cached_record(key, url, dest, size_must_match=True):
    """(record, ok) of a cached file: its sidecar when it is current; ok False when the size differs from the
    sidecar's bytes (size_must_match: the caller downloads the file again). Otherwise a file without a current sidecar
    (none, no sha256, or the file written after it) gets its bytes and sha256 computed and the sidecar written (url,
    file time, bytes, sha256, release; the url, time and release of an earlier sidecar kept)."""
    size = os.path.getsize(dest)
    meta = _read_sidecar(dest)
    if size_must_match and meta and meta.get("bytes") is not None and int(meta.get("bytes") or -1) != size:
        return meta, False
    if _sidecar_stale(dest, meta):
        if meta.get("sha256"):
            log(f"  {key}: the cached file differs from its sidecar record (size or time); sha256 computed again")
        meta = {k: v for k, v in meta.items() if k not in ROW_COUNT_KEYS}      # counts of another file: dropped
        meta.setdefault("url", url)
        meta.setdefault("downloaded", datetime.datetime.fromtimestamp(
            os.path.getmtime(dest), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        meta.setdefault("last_modified", "")
        meta["bytes"] = size
        meta["sha256"] = file_sha256(dest)
        meta.setdefault("release", _release(key, url, last_modified=meta.get("last_modified", "")))
        try:
            write_json(meta, _sidecar_path(dest))
        except OSError as e:
            log(f"  {key}: the sidecar could not be written ({e}); the file is used")
    return meta, True


def _rec(src, dest, status, error="", meta=None):
    meta = meta or {}
    return {"url": src["url"], "file": dest, "status": status, "error": error,
            "downloaded": meta.get("downloaded"), "bytes": meta.get("bytes"), "sha256": meta.get("sha256"),
            "release": meta.get("release"), "last_modified": meta.get("last_modified") or None}


def fetch(src, cache_dir, offline=False, refresh=False, tries=4, timeout=120, size=None, last_modified=""):
    """(path of the source's file in the cache or None, its sources.json record). A cached file is used when its
    size equals the sidecar's bytes (unless refresh); offline and not cached: status offline; a failed download
    keeps nothing new (the .part is removed) and is recorded as failed."""
    dest = os.path.join(cache_dir, src["file"])
    if not refresh and os.path.exists(dest) and os.path.getsize(dest) > 0:
        meta, ok = _cached_record(src["key"], src["url"], dest)
        if ok:
            return dest, _rec(src, dest, "cached", meta=meta)
        log(f"  {src['key']}: the cached file's size differs from its sidecar; downloading it again")
    if offline:
        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            meta, _ok = _cached_record(src["key"], src["url"], dest, size_must_match=False)
            return dest, _rec(src, dest, "cached", meta=meta)
        return None, _rec(src, None, "offline", "not cached; no download (--offline)")
    tries = int(src.get("tries", tries))
    timeout = float(src.get("timeout", timeout))
    tmp = dest + ".part"
    t0 = time.time()
    log(f"  {src['key']}: downloading {src['url']} ({_mb(size)})")
    used = src["url"]
    try:
        res, err = _retry(lambda: _stream_to(src["url"], tmp, timeout), tries, src["key"])
        if res is None and src.get("paged"):
            log(f"    {src['key']}: {err}; trying the paginated endpoint")
            used = src["paged"]
            try:
                res = _uniprot_paged(src["paged"], tmp, timeout=min(timeout, 120), tries=4)
            except (OSError, ValueError, http.client.HTTPException) as e:
                res, err = None, f"{err}; paginated: {e}"
        if res is None:
            log(f"  {src['key']}: download failed ({err}); continuing without it")
            return None, _rec(src, None, "failed", err)
        n, lm, sha, hdr = res
        replace_file(tmp, dest)
    finally:
        _drop(tmp)
    meta = {"url": used, "downloaded": _now(), "last_modified": lm or last_modified, "bytes": int(n), "sha256": sha,
            "release": _release(src["key"], src["url"], hdr, lm or last_modified)}
    write_json(meta, _sidecar_path(dest))
    log(f"  {src['key']}: {_mb(n)} in {time.time() - t0:.0f} s")
    return dest, _rec(src, dest, "downloaded", meta=meta)


def _uniq_sorted(values, key=None):
    return sorted({v for v in values if v}, key=key)


def _split(text, sep):
    return [x.strip() for x in str(text or "").split(sep) if x.strip()]


def _hgnc_num(hid):
    m = re.search(r"(\d+)$", str(hid or ""))
    return int(m.group(1)) if m else 0


def _num_key(text):
    """Numeric part of an id ('CHEMBL25' -> 25, '1017' -> 1017) for ordering; 0 when none."""
    m = re.search(r"(\d+)$", str(text or ""))
    return int(m.group(1)) if m else 0


# ----------------------------------------------------------------------------- source readers
def read_hgnc(path):
    """The approved HGNC records (a missing status counts as Approved), fields stripped, version suffixes removed from
    ensembl_gene_id (the e1e107c reader; tests/test_mechanisms reads it)."""
    return _read_hgnc_all(path)[0]


def _read_hgnc_all(path):
    """(approved records, records read, records not approved)."""
    h = pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False, na_values=[""], low_memory=False)
    miss = {"hgnc_id", "symbol", "ensembl_gene_id"} - set(h.columns)
    if miss:
        raise ValueError(f"not an HGNC complete set (no column {', '.join(sorted(miss))})")
    n_read = len(h)
    if "status" in h:
        h = h[h["status"].fillna("Approved") == "Approved"]
    for c in ("hgnc_id", "symbol", "name", "locus_group", "locus_type", "location", "alias_symbol", "prev_symbol",
              "gene_group", "gene_group_id", "entrez_id", "ensembl_gene_id", "uniprot_ids"):
        h[c] = h[c].fillna("").astype(str).str.strip() if c in h else ""
    h["ensembl_gene_id"] = h["ensembl_gene_id"].str.replace(r"\.\d+$", "", regex=True)
    h = h.reset_index(drop=True)
    return h, n_read, n_read - len(h)


_GTF_ATTR = re.compile(r'(gene_id|gene_name|gene_biotype) "([^"]*)"')
_STRAND = {"+": 1, "-": -1}


def _parse_gtf(path):
    """(gene rows, protein_id -> gene_id of the CDS rows) of a GTF, streamed."""
    cols = {k: [] for k in ("gene_id", "gene_name", "gene_biotype", "chrom", "start", "end", "strand")}
    prot = {}
    tag = 'protein_id "'
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            p = line.split("\t", 8)
            if len(p) < 9:
                continue
            if p[2] == "gene":
                a = dict(_GTF_ATTR.findall(p[8]))
                cols["gene_id"].append(a.get("gene_id", ""))
                cols["gene_name"].append(a.get("gene_name", ""))
                cols["gene_biotype"].append(a.get("gene_biotype", ""))
                cols["chrom"].append(p[0])
                cols["start"].append(int(p[3]))
                cols["end"].append(int(p[4]))
                cols["strand"].append(_STRAND.get(p[6], 0))
            elif p[2] == "CDS":
                s = p[8]
                i = s.find(tag)
                if i < 0:
                    continue
                pid = s[i + len(tag):s.find('"', i + len(tag))]
                if pid not in prot:
                    m = _GTF_ATTR.search(s)
                    prot[pid] = m.group(2) if m and m.group(1) == "gene_id" else ""
    genes = pd.DataFrame({"gene_id": pd.Series(cols["gene_id"], dtype=object),
                          "gene_name": pd.Series(cols["gene_name"], dtype=object),
                          "gene_biotype": pd.Series(cols["gene_biotype"], dtype=object),
                          "chrom": pd.Series(cols["chrom"], dtype=object),
                          "start": np.asarray(cols["start"], dtype=np.int64),
                          "end": np.asarray(cols["end"], dtype=np.int64),
                          "strand": np.asarray(cols["strand"], dtype=np.int8)})
    prots = pd.DataFrame({"protein_id": pd.Series(list(prot), dtype=object),
                          "gene_id": pd.Series(list(prot.values()), dtype=object)})
    return genes, prots


def read_gtf(path, gtf_meta=None):
    """(gene rows, proteins) of the GTF; the parsed tables are cached as <cache>/gtf_genes.parquet and
    gtf_proteins.parquet and reused only when their sidecar records the GTF's bytes and sha256 (2.4.1)."""
    cache = os.path.dirname(path)
    gp, pp = os.path.join(cache, "gtf_genes.parquet"), os.path.join(cache, "gtf_proteins.parquet")
    meta = gtf_meta or {"bytes": os.path.getsize(path), "sha256": file_sha256(path)}
    want = {"gtf_bytes": int(meta.get("bytes") or 0), "gtf_sha256": str(meta.get("sha256") or "")}
    side = _read_sidecar(gp)
    if os.path.exists(gp) and os.path.exists(pp) and side.get("gtf_bytes") == want["gtf_bytes"] \
            and side.get("gtf_sha256") == want["gtf_sha256"] and want["gtf_sha256"]:
        try:
            return pd.read_parquet(gp), pd.read_parquet(pp)
        except (OSError, ValueError):
            pass
    genes, prots = _parse_gtf(path)
    for df, p in ((genes, gp), (prots, pp)):
        tmp = p + ".part"
        try:
            df.to_parquet(tmp, index=False)
            replace_file(tmp, p)
        except OSError as e:
            log(f"  ensembl: the parsed GTF could not be cached ({e})")
        finally:
            _drop(tmp)
    try:
        write_json(want, _sidecar_path(gp))
    except OSError:
        pass
    return genes, prots


def read_uniprot(path):
    """(the reviewed entries of a UniProt TSV, the accessions of the rows not marked reviewed: not read, counted)."""
    u = pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False, na_values=[""])
    ren = {"Entry": "accession", "Reviewed": "reviewed", "Gene Names (primary)": "gene_primary",
           "Protein names": "protein_names", "Function [CC]": "cc_function", "HGNC": "xref_hgnc",
           "GeneID": "xref_geneid"}
    if "Entry" not in u.columns:
        raise ValueError("not a UniProt TSV (no 'Entry' column)")
    u = u.rename(columns=ren)
    for c in ren.values():
        u[c] = u[c].fillna("").astype(str) if c in u else ""
    ok = u["reviewed"].str.lower().isin(["reviewed", "true", ""])
    skipped = u.loc[~ok, "accession"].astype(str).tolist()
    u = u[ok].reset_index(drop=True)
    u["protein_name"] = u["protein_names"].map(_recommended_name)
    u["function"] = u["cc_function"].map(shorten_function)
    return u, skipped


def _recommended_name(s):
    """UniProt 'Protein names' = recommended name, then (alternative names) and [Cleaved into: ...]: the first
    part, cut at the first ' (' or ' [' outside brackets."""
    s = str(s or "")
    depth = 0
    for i, ch in enumerate(s):
        if ch in "([" and depth == 0 and i > 0 and s[i - 1] == " ":
            return s[:i].strip()
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
    return s.strip()


_ECO = re.compile(r"\s*\{ECO:[^}]*\}")
_REFS = re.compile(r"\s*\((?:PubMed:\d+|Ref\.\d+)(?:\s*,\s*(?:PubMed:\d+|Ref\.\d+))*\)")


def shorten_function(s, maxlen=None):
    """UniProt function text without the 'FUNCTION: ' labels and the {ECO:...} / (PubMed:...) tags, at most maxlen
    (FUNCTION_MAX) characters, cut at a sentence end when one is in the second half (the e1e107c rule)."""
    maxlen = FUNCTION_MAX if maxlen is None else maxlen
    s = str(s or "")
    if not s:
        return ""
    s = re.sub(r"(^|\s)FUNCTION:\s*", r"\1", s)
    s = _ECO.sub("", s)
    s = _REFS.sub("", s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s+([.,;:])", r"\1", s)
    s = re.sub(r"\.(?:\s*\.)+", ".", s).strip()
    if len(s) > maxlen:
        cut = s.rfind(". ", 0, maxlen - 1)
        s = s[:cut + 1] if cut >= maxlen // 2 else s[:maxlen - 1].rstrip() + "…"
    return s


def read_ncbi(path):
    """(human (#tax_id 9606) rows of NCBI gene_summary: GeneID -> Summary of the first row of an id, the GeneIDs of
    the later rows of an id: not read, counted), streamed."""
    ids, summ = [], []
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
        header = fh.readline().lstrip("#").rstrip("\n").split("\t")
        ix = {c: i for i, c in enumerate(header)}
        gi, si = ix.get("GeneID", 1), ix.get("Summary", 3)
        for line in fh:
            if not line.startswith("9606\t"):
                continue
            p = line.rstrip("\n").split("\t")
            if len(p) > max(gi, si):
                ids.append(p[gi].strip())
                summ.append(p[si])
    s = pd.Series(summ, index=pd.Index(ids, name="entrez_id"), name="ncbi_summary", dtype=object)
    dup = s.index.duplicated()
    return s[~dup], [str(x) for x in s.index[dup]]


def read_gmt(path):
    """(name, id or url, [members as listed]) per line of a GMT file, or of the single .gmt inside a .zip."""
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist() if n.lower().endswith(".gmt"))
            with z.open(name) as raw:
                text = io.TextIOWrapper(raw, encoding="utf-8", errors="replace").read()
    else:
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    sets = []
    for line in text.splitlines():
        p = line.rstrip("\n").split("\t")
        if len(p) >= 2 and p[0].strip():
            sets.append((p[0].strip(), p[1].strip(), [g.strip() for g in p[2:] if g.strip()]))
    return sets


# ----------------------------------------------------------------------------- Compara (2.4.10)
def _compara_iter(lines):
    """(header, iterator of kept rows, counter) over the lines of a Compara homologies TSV: the human paralogue rows
    (homology_species 'homo_sapiens', homology_type containing 'paralog'), COMPARA_KEEP columns; counter['read']
    counts the rows read."""
    it = iter(lines)
    head = next(it, "").rstrip("\n").split("\t")
    ix = {c: i for i, c in enumerate(head)}
    miss = [c for c in COMPARA_KEEP if c not in ix]
    if miss:
        raise ValueError(f"not a Compara homologies table (no column {', '.join(miss)})")
    sp = ix.get("homology_species")
    ty = ix["homology_type"]
    keep = [ix[c] for c in COMPARA_KEEP]
    top = max(keep + ([sp] if sp is not None else []))
    counter = {"read": 0}

    def rows():
        for line in it:
            counter["read"] += 1
            p = line.rstrip("\n").split("\t")
            if len(p) <= top or "paralog" not in p[ty] or (sp is not None and p[sp] != "homo_sapiens"):
                continue
            yield [p[i] for i in keep]
    return list(COMPARA_KEEP), rows(), counter


def _csv_batches(path, delimiter, columns, block_rows, line_bytes, bad=None):
    """Tables of a delimited text file (gzip when the name ends in .gz) read by pyarrow in blocks of about block_rows
    lines (block_rows x line_bytes bytes of text); columns: name -> Arrow type of the columns read. A line with another
    number of fields is skipped and its text (first 80 characters) appended to bad."""
    import pyarrow as pa
    import pyarrow.csv as pacsv

    def skip(row):
        if bad is not None:
            bad.append(str(row.text or "")[:80])
        return "skip"
    ro = pacsv.ReadOptions(block_size=int(max(1 << 16, block_rows * line_bytes)), use_threads=False)
    po = pacsv.ParseOptions(delimiter=delimiter, quote_char=False, invalid_row_handler=skip)
    co = pacsv.ConvertOptions(include_columns=list(columns), column_types=dict(columns), strings_can_be_null=False)
    with pacsv.open_csv(path, read_options=ro, parse_options=po, convert_options=co) as rd:
        for batch in rd:
            if batch.num_rows:
                yield pa.Table.from_batches([batch])


def _header(path):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8", errors="replace") as fh:
        return fh.readline().rstrip("\n").split("\t")


class _Codes:
    """Provisional int32 codes of the distinct texts of a column read in blocks (first-seen order); ranks() gives each
    code's rank in code-point order once every block is read."""

    def __init__(self):
        self.code = {}

    def of(self, col):
        d = (col.combine_chunks() if hasattr(col, "combine_chunks") else col).dictionary_encode()
        m = np.fromiter((self.code.setdefault(x, len(self.code)) for x in d.dictionary.to_pylist()), dtype=np.int32,
                        count=len(d.dictionary))
        return m[np.asarray(d.indices, dtype=np.int64)] if len(m) else np.zeros(len(d), dtype=np.int32)

    def ranks(self):
        """(texts in code-point order, rank of each provisional code)."""
        names = list(self.code)
        order = sorted(range(len(names)), key=names.__getitem__)
        rank = np.empty(len(names), dtype=np.int32)
        rank[np.asarray(order, dtype=np.int64)] = np.arange(len(names), dtype=np.int32)
        return [names[i] for i in order], rank


def read_compara(path, memory_gb=4.0, bad=None):
    """The human paralogue rows of a Compara homologies TSV (the whole file, or the filtered cache), gzipped or plain,
    read in blocks of COMPARA_READ_ROWS (fewer with little memory) and held as codes: (gene names in code-point
    order, gene_stable_id ranks, homology_gene_stable_id ranks, homology types in code-point order, type ranks,
    identity float32 (NaN when not a number)). The whole file keeps the rows of homology_species homo_sapiens with a
    homology_type containing 'paralog' (as the stream does); a line with another number of fields goes to bad."""
    import pyarrow as pa
    import pyarrow.compute as pc
    head = _header(path)
    miss = [c for c in COMPARA_KEEP if c not in head]
    if miss:
        raise ValueError(f"not a Compara homologies table (no column {', '.join(miss)})")
    cols = {"gene_stable_id": pa.string(), "homology_gene_stable_id": pa.string(), "homology_type": pa.string(),
            "identity": pa.string()}
    if "homology_species" in head:
        cols["homology_species"] = pa.string()
    block = common.chunk_size(memory_gb, COMPARA_ROW_HOLD, COMPARA_READ_ROWS, share=0.1, floor=1000) or 1
    genes, types = _Codes(), _Codes()
    ga, gb, ty, iden = [], [], [], []
    for t in _csv_batches(path, "\t", cols, block, COMPARA_LINE_BYTES, bad):
        keep = pc.match_substring(t.column("homology_type"), "paralog")
        if "homology_species" in cols:
            keep = pc.and_(keep, pc.equal(t.column("homology_species"), "homo_sapiens"))
        t = t.filter(keep)
        if not t.num_rows:
            continue
        ga.append(genes.of(t.column("gene_stable_id")))
        gb.append(genes.of(t.column("homology_gene_stable_id")))
        ty.append(types.of(t.column("homology_type")).astype(np.int16))
        ic = t.column("identity").combine_chunks()
        try:
            iv = np.asarray(pc.cast(ic, pa.float32()).fill_null(np.nan), dtype=np.float32)
        except (pa.ArrowInvalid, pa.ArrowNotImplementedError):          # a text that is not a number: NaN
            iv = pd.to_numeric(pd.Series(ic.to_pylist(), dtype=object), errors="coerce").to_numpy(np.float32)
        iden.append(iv)
    cat = (lambda x, dt: np.concatenate(x) if x else np.zeros(0, dtype=dt))
    ga, gb, ty, iden = cat(ga, np.int32), cat(gb, np.int32), cat(ty, np.int16), cat(iden, np.float32)
    gnames, grank = genes.ranks()
    tnames, trank = types.ranks()
    return gnames, grank[ga], grank[gb], tnames, trank[ty].astype(np.int16), iden


class _Counted:
    """A response read through it logs the compressed bytes read so far every `step` bytes ('compara: 30 MB of 140
    (95 s)'), so a slow link shows progress."""

    def __init__(self, r, what, total=None, step=None):
        self.r, self.what, self.total, self.step = r, what, total, step or PROGRESS_STEP
        self.n, self.nxt, self.t0 = 0, self.step, time.time()

    def read(self, size=-1):
        b = self.r.read(size)
        self.n += len(b)
        if self.n >= self.nxt:
            log(f"      {self.what}: {self.n / 1e6:,.0f} MB" + (f" of {self.total / 1e6:,.0f}" if self.total else "")
                + f" ({time.time() - self.t0:.0f} s)")
            while self.nxt <= self.n:
                self.nxt += self.step
        return b


def _compara_stream(url, tmp, timeout):
    """One GET of the Compara file, decompressed and filtered on the fly (never kept whole): the human paralogue rows
    are appended to tmp (gzip, one open handle) every COMPARA_BLOCK_ROWS rows. Logs the compressed MB read every
    PROGRESS_STEP bytes. Returns (bytes written, Last-Modified)."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    t0 = time.time()
    n_kept = 0
    try:
        with urlopen(req, timeout) as r, gzip.open(tmp, "wt", encoding="utf-8") as out:
            lm = r.headers.get("Last-Modified", "") or ""
            cl = r.headers.get("Content-Length", "") or ""
            src = _Counted(r, "compara", int(cl) if cl.isdigit() else None)
            with gzip.GzipFile(fileobj=src) as gz:
                text = io.TextIOWrapper(gz, encoding="utf-8", errors="replace")
                cols, rows, counter = _compara_iter(text)
                out.write("\t".join(cols) + "\n")
                block = []
                for x in rows:
                    block.append("\t".join(x) + "\n")
                    if len(block) >= COMPARA_BLOCK_ROWS:
                        out.writelines(block)
                        n_kept += len(block)
                        block = []
                out.writelines(block)
                n_kept += len(block)
    except (EOFError, zlib.error) as e:                        # a cut-off transfer: retried like any other
        raise ValueError(f"the download ended early ({type(e).__name__}: {e})") from e
    if not n_kept:
        raise ValueError("no human paralogue rows in the file")
    log(f"    compara: {counter['read']:,} rows read, {n_kept:,} human paralogue rows kept ({time.time() - t0:.0f} s)")
    return os.path.getsize(tmp), lm


def fetch_compara(cache_dir, offline=False, refresh=False, tries=4, timeout=120):
    """(path of the filtered cache file or None, its sources.json record): cached unless refresh; offline and not
    cached: offline; a failed download keeps an older cache file (status failed, the older file used)."""
    dest = os.path.join(cache_dir, COMPARA["file"])
    have = os.path.exists(dest) and os.path.getsize(dest) > 0
    if have and (not refresh or offline):
        meta, ok = _cached_record("compara", COMPARA["url"], dest, size_must_match=not offline)
        if ok or offline:
            return dest, _rec(COMPARA, dest, "cached", meta=meta)
    if offline:
        return None, _rec(COMPARA, None, "offline", "not cached; no download (--offline)")
    tmp = dest + ".part"
    t0 = time.time()
    log(f"  compara: streaming {COMPARA['url']} (~140 MB; only the human paralogue rows are kept; progress every "
        f"{PROGRESS_STEP >> 20} MB)")
    try:
        res, err = _retry(lambda: _compara_stream(COMPARA["url"], tmp, timeout), tries, "compara")
        if res is None:
            log(f"  compara: download failed ({err}); " + ("the older copy is used" if have else
                                                           "continuing without it"))
            if have:
                meta, _ok = _cached_record("compara", COMPARA["url"], dest, size_must_match=False)
                return dest, _rec(COMPARA, dest, "failed", f"{err} (the older cached copy is used)", meta)
            return None, _rec(COMPARA, None, "failed", err)
        n, lm = res
        replace_file(tmp, dest)
    finally:
        _drop(tmp)
    meta = {"url": COMPARA["url"], "downloaded": _now(), "last_modified": lm, "bytes": int(n),
            "sha256": file_sha256(dest), "release": _release("compara", COMPARA["url"]),
            "kept": "rows with homology_species homo_sapiens and a homology_type containing 'paralog'; columns "
                    + ", ".join(COMPARA_KEEP)}
    write_json(meta, _sidecar_path(dest))
    log(f"  compara: {_mb(n)} kept in {time.time() - t0:.0f} s")
    return dest, _rec(COMPARA, dest, "downloaded", meta=meta)


# ----------------------------------------------------------------------------- drug name rules (1.2)
def name_without_bracket_suffix(name):
    """The label with one trailing bracketed group removed ('Topotecan (hydrochloride)' -> 'Topotecan')."""
    return re.sub(BRACKET_RE, "", str(name)).strip()


def _salt_words_cut(name):
    """name_without_bracket_suffix without trailing SALT_WORDS (case kept; more than one word left)."""
    w = name_without_bracket_suffix(name).split()
    while len(w) > 1 and w[-1].lower().strip(",.") in SALT_WORDS:
        w.pop()
    return " ".join(w)


def greek_spelt(text):
    return "".join(GREEK.get(c, c) for c in str(text))


def salt_words_removed(name):
    """_salt_words_cut, Greek letters spelt out, upper case (the e1e107c molecule key)."""
    return greek_spelt(_salt_words_cut(name)).upper()


def cation_first(name):
    """'<B> <A>' for a label '<A> (<B>)' with B in CATIONS ('Lactate (calcium)' -> 'calcium Lactate'); None
    otherwise."""
    m = re.match(CATION_RE, str(name))
    if m and m.group(2).strip().lower() in CATIONS:
        return f"{m.group(2).strip()} {m.group(1).strip()}"
    return None


def name_variants(drug):
    """[(code, text)] looked up in ChEMBL: NAME_RULES codes 0-3 (label, name_without_bracket_suffix, cation_first,
    salt words removed with case kept), each then Greek-spelt (code + 4); a text equal (upper case) to an earlier one
    is not repeated."""
    cand = [(0, str(drug)), (1, name_without_bracket_suffix(drug))]
    cf = cation_first(drug)
    if cf is not None:
        cand.append((2, cf))
    cand.append((3, _salt_words_cut(drug)))
    out, seen = [], set()
    for code, nm in cand:
        for c, v in ((code, nm), (code + 4, greek_spelt(nm))):
            v = v.strip()
            if v and v.upper() not in seen:
                seen.add(v.upper())
                out.append((c, v))
    return out


def combination_parts(drug):
    """'Sacubitril/Valsartan' -> ['Sacubitril', 'Valsartan']; [] for a single compound."""
    parts = [p.strip() for p in name_without_bracket_suffix(drug).split("/") if p.strip()]
    return parts if len(parts) > 1 else []


# ----------------------------------------------------------------------------- ChEMBL (2.4.7)
class _Req:
    """JSON GETs / form POSTs with _retry; counts requests; raises OSError on a final failure. Logs one line per
    request ('chembl by name 12, request 30 of about 52 (95 s)')."""

    def __init__(self, tries, timeout, expected=None):
        self.tries, self.timeout, self.n, self.t, self.expected = tries, timeout, {}, time.time(), expected

    def json(self, what, url, form=None):
        def go():
            data = urllib.parse.urlencode(form, safe=",").encode() if form is not None else None
            hdr = {"User-Agent": UA, "Accept": "application/json"}
            if data is not None:
                hdr["Content-Type"] = "application/x-www-form-urlencoded"
            with urlopen(urllib.request.Request(url, data=data, headers=hdr), self.timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        res, err = _retry(go, self.tries, what)
        self.n[what] = self.n.get(what, 0) + 1
        tot = sum(self.n.values())
        log(f"    {what} {self.n[what]}, request {tot}" + (f" of about {self.expected}" if self.expected else "")
            + f" ({time.time() - self.t:.0f} s)" + ("" if res is not None else f": failed ({err})"))
        if res is None:
            raise OSError(f"{what}: {err}")
        return res

    def chembl(self, what, resource, params):
        """Every page of a ChEMBL resource (a resource name, or its full URL without '.json')."""
        q = dict(params, limit=1000, offset=0, format="json")
        base = resource if resource.startswith("http") else f"{CHEMBL_API}/{resource}"
        out = []
        while True:
            d = self.json(what, f"{base}.json?" + urllib.parse.urlencode(q, safe=","))
            out.extend(next((v for k, v in d.items() if k != "page_meta"), []))
            if not (d.get("page_meta") or {}).get("next"):
                return out
            q["offset"] += q["limit"]


def _mol(m):
    h = m.get("molecule_hierarchy") or {}
    return {"id": m["molecule_chembl_id"], "pref_name": m.get("pref_name") or "",
            "parent": h.get("parent_chembl_id") or m["molecule_chembl_id"], "max_phase": m.get("max_phase"),
            "type": m.get("molecule_type") or "", "atc": m.get("atc_classifications") or [],
            "synonyms": sorted({(s.get("molecule_synonym") or "").strip().upper()
                                for s in m.get("molecule_synonyms") or []} - {""})}


def _fetch(drugs, R):
    """The ChEMBL records of the drugs: molecules by structure (PubChem id -> InChIKey) and by name (pref_name and
    synonyms of every name_variants text; combinations by part), their parents, every action-and-target record of the
    parents (with mec_id and every reference) and the records' targets. The snapshot keeps the e1e107c keys."""
    mols = {}
    cids = sorted({c for c in drugs["pubchem_cid"] if c}, key=int)
    ikey, structure = {}, "no PubChem ids"
    if cids:
        try:
            r = R.json("pubchem InChIKeys", PUBCHEM_INCHIKEY, form={"cid": ",".join(cids)})
            ikey = {str(p["CID"]): p["InChIKey"] for p in (r.get("PropertyTable") or {}).get("Properties") or []
                    if p.get("InChIKey")}
            structure = f"InChIKeys of {len(ikey)} of {len(cids)} PubChem ids"
        except OSError as e:                          # names still match; the structure route is empty
            structure = f"{NAME_ONLY} ({e}): matched by name only"
            log(f"    chembl: {structure}")
    by_key = {}
    keys = sorted(set(ikey.values()))
    for i in range(0, len(keys), CHEMBL_BATCH):
        for m in R.chembl("chembl by InChIKey", "molecule", {"molecule_structures__standard_inchi_key__in":
                                                              ",".join(keys[i:i + CHEMBL_BATCH]),
                                                              "only": CHEMBL_MOL_ONLY + ",molecule_structures"}):
            k = (m.get("molecule_structures") or {}).get("standard_inchi_key") or ""
            by_key.setdefault(k, set()).add(m["molecule_chembl_id"])
            mols[m["molecule_chembl_id"]] = dict(_mol(m), inchikey=k)
    variants = {d: name_variants(d) for d in drugs["drug"]}
    parts = {d: combination_parts(d) for d in drugs["drug"]}
    allnames = sorted({v.upper() for d in variants for _, v in variants[d]} | {p.upper() for d in parts
                                                                               for p in parts[d]})
    plain, comma = [n for n in allnames if "," not in n], [n for n in allnames if "," in n]
    for fld in ("pref_name__in", "molecule_synonyms__synonyms__in"):
        for i in range(0, len(plain), CHEMBL_NAME_BATCH):
            for m in R.chembl("chembl by name", "molecule", {fld: ",".join(plain[i:i + CHEMBL_NAME_BATCH]),
                                                             "only": CHEMBL_MOL_ONLY}):
                mols.setdefault(m["molecule_chembl_id"], _mol(m))
    for n_ in comma:                                  # a comma would split the __in list
        for fld in ("pref_name__iexact", "molecule_synonyms__molecule_synonym__iexact"):
            for m in R.chembl("chembl by name", "molecule", {fld: n_, "only": CHEMBL_MOL_ONLY}):
                mols.setdefault(m["molecule_chembl_id"], _mol(m))
    by_pref, by_syn = {}, {}
    for m in mols.values():
        if m["pref_name"]:
            by_pref.setdefault(m["pref_name"].upper(), set()).add(m["id"])
        for s in m["synonyms"]:
            by_syn.setdefault(s, set()).add(m["id"])

    def lookup(text):
        return [{"field": f, "ids": sorted(ix[text.upper()])} for f, ix in (("pref_name", by_pref),
                                                                           ("synonym", by_syn)) if text.upper() in ix]
    want = sorted({m["parent"] for m in mols.values()} - set(mols))
    for i in range(0, len(want), CHEMBL_BATCH):
        for m in R.chembl("chembl parents", "molecule", {"molecule_chembl_id__in": ",".join(want[i:i + CHEMBL_BATCH]),
                                                         "only": CHEMBL_MOL_ONLY}):
            mols[m["molecule_chembl_id"]] = _mol(m)
    want = sorted(i for i, m in mols.items() if "inchikey" not in m)
    for i in range(0, len(want), CHEMBL_BATCH):
        ids = ",".join(want[i:i + CHEMBL_BATCH])
        for m in R.chembl("chembl structures", "molecule", {"molecule_chembl_id__in": ids,
                                                            "only": "molecule_chembl_id,molecule_structures"}):
            mols[m["molecule_chembl_id"]]["inchikey"] = (m.get("molecule_structures") or {}).get(
                "standard_inchi_key") or ""
    parents = sorted({m["parent"] for m in mols.values()})
    recs = []
    for i in range(0, len(parents), CHEMBL_BATCH):
        for x in R.chembl("chembl action records", CHEMBL_ACTION_URL,
                          {"parent_molecule_chembl_id__in": ",".join(parents[i:i + CHEMBL_BATCH])}):
            refs = x.get("mechanism_refs") or []
            recs.append({"parent": x.get("parent_molecule_chembl_id") or "", "molecule": x.get("molecule_chembl_id")
                         or "", "mec_id": x.get("mec_id"), "action_type": x.get("action_type") or "",
                         "mechanism_of_action": x.get("mechanism_of_action") or "",
                         "target": x.get("target_chembl_id") or "", "direct_interaction": x.get("direct_interaction"),
                         "binding_site_comment": x.get("binding_site_comment") or "",
                         "refs": [f"{r.get('ref_type')}: {r.get('ref_url') or r.get('ref_id')}" for r in refs],
                         "ref_ids": [f"{r.get('ref_type')}:{r.get('ref_id')}" for r in refs]})
    tids = sorted({m["target"] for m in recs if m["target"]})
    targets = {}
    for i in range(0, len(tids), CHEMBL_BATCH):
        for t in R.chembl("chembl targets", "target", {"target_chembl_id__in": ",".join(tids[i:i + CHEMBL_BATCH])}):
            targets[t["target_chembl_id"]] = {
                "pref_name": t.get("pref_name") or "", "type": t.get("target_type") or "",
                "organism": t.get("organism") or "",
                "components": [{"accession": c.get("accession") or "", "type": c.get("component_type") or "",
                                "gene_symbol": next((s["component_synonym"] for s in c.get("target_component_synonyms")
                                                     or [] if s.get("syn_type") == "GENE_SYMBOL"), "")}
                               for c in t.get("target_components") or []]}
    st = R.json("chembl status", f"{CHEMBL_API}/status.json")
    rows = [{"drug": d, "pubchem_cid": c, "inchikey": ikey.get(c, ""),
             "structure_ids": sorted(by_key.get(ikey.get(c, ""), ())),
             "names": [dict(h, rule=SNAPSHOT_RULE_WORDS[r % 4], code=r, text=v) for r, v in variants[d]
                       for h in lookup(v)],
             "parts": [{"text": p, "hits": lookup(p)} for p in parts[d]]}
            for d, c in zip(drugs["drug"], drugs["pubchem_cid"])]
    return {"source": "ChEMBL web services (molecules, action records, targets); PubChem (PubChem id -> InChIKey)",
            "chembl_release": st.get("chembl_db_version", ""), "chembl_release_date": st.get("chembl_release_date", ""),
            "fetched": _now(), "structure_route": structure, "drugs": rows, "molecules": mols, "mechanisms": recs,
            "targets": targets, "requests": dict(R.n, seconds=round(time.time() - R.t, 1))}


NAME_ONLY = "PubChem not reached"     # the start of a snapshot's structure_route when PubChem failed (_fetch)


def _name_only(snap):
    """True when a ChEMBL snapshot was made without PubChem (matched by name only)."""
    return str((snap or {}).get("structure_route", "")).startswith(NAME_ONLY)


def _covers(snap, drugs):
    have = {(d["drug"], d.get("pubchem_cid", "")) for d in (snap or {}).get("drugs") or []}
    want = list(zip(drugs["drug"], drugs["pubchem_cid"]))
    return sum(1 for w in want if w in have), len(want)


def _chembl_rec(path, status, error="", snap=None, meta=None):
    snap = snap or {}
    meta = meta or {}
    return {"url": CHEMBL_API, "file": path, "status": status, "error": error,
            "downloaded": snap.get("fetched") or meta.get("downloaded"), "requests": snap.get("requests") or None,
            "bytes": meta.get("bytes"), "sha256": meta.get("sha256"),
            "release": snap.get("chembl_release") or None, "last_modified": None,
            "chembl_release": snap.get("chembl_release") or None,
            "structure_route": snap.get("structure_route") or None}


def fetch_chembl(drugs, cache_dir, offline=False, refresh=False, tries=4, timeout=120):
    """(snapshot or None, sources.json record). The cached snapshot is used when it covers every (drug, PubChem id)
    unless refresh. Offline, a snapshot that covers only some drugs (or none) is still read (status offline, error
    'partly cached'). A failed fetch keeps an older snapshot (status failed). A snapshot made without PubChem is
    status failed with error 'PubChem not reached', so the next run with network fetches it again."""
    path = os.path.join(cache_dir, CHEMBL_FILE)
    old = None
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as fh:
                old = json.load(fh)
        except (OSError, ValueError):
            old = None
    meta = _cached_record("chembl", CHEMBL_API, path, size_must_match=False)[0] if old is not None else {}
    k, n = _covers(old, drugs)
    if old is not None and k == n and not refresh and not _name_only(old):
        return old, _chembl_rec(path, "cached", snap=old, meta=meta)
    if offline:
        if old is None:
            return None, _chembl_rec(None, "offline", "not cached; no download (--offline)")
        why = NAME_ONLY if _name_only(old) else f"partly cached: {k} of {n} drugs"
        return old, _chembl_rec(path, "offline", why, snap=old, meta=meta)
    if old is not None and k == n and _name_only(old) and not refresh:
        log(f"  chembl: the cached snapshot was made without PubChem ({NAME_ONLY}): fetching it again")
    est = 8 + 2 * n // CHEMBL_NAME_BATCH + 25
    log(f"  chembl: fetching the records of {n} drugs from {CHEMBL_API} (~{est} requests; one line per request)")
    try:
        snap = _fetch(drugs, _Req(tries, timeout, est))
    except OSError as e:
        log(f"  chembl: download failed ({e}); " + ("the older snapshot is read" if old is not None else
                                                    "continuing without it"))
        err = str(e) + (f" (the older snapshot is read: {k} of {n} drugs)" if old is not None else "")
        return old, _chembl_rec(path if old is not None else None, "failed", err, snap=old, meta=meta)
    tmp = path + ".part"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(snap, fh, ensure_ascii=False)
        replace_file(tmp, path)
    finally:
        _drop(tmp)
    meta = {"url": CHEMBL_API, "downloaded": snap["fetched"], "last_modified": "", "bytes": os.path.getsize(path),
            "sha256": file_sha256(path), "release": snap["chembl_release"], "requests": snap["requests"]}
    write_json(meta, _sidecar_path(path))
    nreq = sum(v for k_, v in snap["requests"].items() if k_ != "seconds")
    log(f"  chembl: {snap['chembl_release']} ({snap['chembl_release_date']}); {nreq} requests in "
        f"{snap['requests']['seconds']:.0f} s; {snap['structure_route']}")
    if _name_only(snap):
        log(f"  chembl: {NAME_ONLY}: the structure route is empty; the next run with network fetches ChEMBL again")
        return snap, _chembl_rec(path, "failed", NAME_ONLY, snap=snap, meta=meta)
    return snap, _chembl_rec(path, "downloaded", snap=snap, meta=meta)


# ----------------------------------------------------------------------------- Tahoe inputs (2.2)
def _input(out, key, columns=None):
    p = os.path.join(out, *INPUTS[key].split("/"))
    if not os.path.exists(p):
        raise FileNotFoundError(f"reference: {INPUTS[key]} is missing; run stage effects first")
    return pd.read_parquet(p, columns=columns)


def tahoe_genes(out):
    """The gene tokens of the key table (atlas/effects/keys/genes.parquet): col, token_id, symbol, ensembl_id,
    reads_total (deprecated name; it read the e1e107c effects index before)."""
    g = _input(out, "genes", ["col", "token_id", "symbol", "ensembl_id", "reads_total"])
    g["symbol"] = g["symbol"].fillna("").astype(str)
    g["ensembl_id"] = g["ensembl_id"].fillna("").astype(str)
    return g.sort_values("col", kind="stable").reset_index(drop=True)


def _meta_text(v):
    """A metadata or record value as text: '' for null, integral numbers without '.0', other values as given."""
    if v is None:
        return ""
    if isinstance(v, (bool, np.bool_)):
        return str(bool(v))
    if isinstance(v, (float, np.floating)):
        if not np.isfinite(v):
            return ""
        return f"{int(v)}" if float(v).is_integer() else format(float(v), ".15g")
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    return str(v)


def _file_index(out):
    try:
        return common.read_json(os.path.join(out, *INPUTS["file_index"].split("/"))) or {}
    except (OSError, ValueError):
        return {}


def _paths(v):
    if isinstance(v, str):
        return [v]
    return [str(x) for x in (v or []) if isinstance(x, str)]


def _drug_tables(out):
    """(drugs: one row per design drug with the joined metadata columns, n_metadata_rows and pubchem_cid_first;
    variants: the distinct metadata tuples; tahoe_annotation record)."""
    import pyarrow.parquet as pq
    k = _input(out, "drugs", ["drug_rank", "drug", "is_vehicle"]).sort_values("drug_rank", kind="stable")
    k = k.reset_index(drop=True)
    k["drug"] = k["drug"].astype(str)
    idx = _file_index(out)
    listed = _paths(idx.get("drug"))
    files = [p for p in listed if os.path.isfile(p)]
    meta = list(DRUG_META_COLUMNS[1:])
    frames, present = [], set()
    for p in files:
        names = set(pq.read_schema(p).names)
        cols = [c for c in DRUG_META_COLUMNS if c in names]
        if "drug" not in cols:
            continue
        present.update(cols)
        frames.append(pd.read_parquet(p, columns=cols))
    rows = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=list(DRUG_META_COLUMNS))
    for c in DRUG_META_COLUMNS:
        rows[c] = [_meta_text(v) for v in rows[c]] if c in rows and len(rows) else pd.Series([""] * len(rows),
                                                                                              dtype=object)
    rank = dict(zip(k["drug"], k["drug_rank"].astype(int)))
    rows["drug_rank"] = [rank.get(d, -1) for d in rows["drug"]]
    tup = rows.groupby(["drug_rank", "drug"] + meta, sort=False, dropna=False).size().reset_index(name="n_rows")
    tup["_t"] = [tuple(x) for x in tup[meta].itertuples(index=False, name=None)]
    des = tup[tup["drug_rank"] >= 0].sort_values(["drug_rank", "_t"], kind="stable").copy()
    des["variant"] = des.groupby("drug_rank").cumcount()
    oth = tup[tup["drug_rank"] < 0].copy()
    oth["_k"] = [(d,) + t for d, t in zip(oth["drug"], oth["_t"])]
    oth = oth.sort_values("_k", kind="stable")
    oth["variant"] = np.arange(len(oth))
    var = pd.concat([des, oth.drop(columns="_k")], ignore_index=True)
    var = pd.DataFrame({"drug_rank": var["drug_rank"].astype(np.int32), "variant": var["variant"].astype(np.int16),
                        "drug": var["drug"].astype(object), **{c: var[c].astype(object) for c in meta},
                        "n_rows": var["n_rows"].astype(np.int16)})
    d = k.copy()
    by = {r: g for r, g in rows[rows["drug_rank"] >= 0].groupby("drug_rank")}
    for c in meta:
        d[c] = ["" if r not in by else " || ".join(sorted(set(by[r][c]))) for r in d["drug_rank"]]
    d["n_metadata_rows"] = [0 if r not in by else len(by[r]) for r in d["drug_rank"]]
    d["n_variants"] = [int((var["drug_rank"] == r).sum()) for r in d["drug_rank"]] if len(var) else 0

    def first_cid(r):
        if r not in by:
            return ""
        c = sorted({x for x in by[r]["pubchem_cid"] if x.isdigit()}, key=int)
        return c[0] if c else ""
    d["pubchem_cid_first"] = [first_cid(r) for r in d["drug_rank"]]
    info = {"files": files, "status": "read" if frames else "absent",
            "columns_read": [c for c in DRUG_META_COLUMNS if c in present],
            "columns_absent": [c for c in DRUG_META_COLUMNS if c not in present],
            "columns_not_read": dict(DRUG_META_NOT_READ), "pseudobulk": _paths(idx.get("pseudobulk"))}
    return d, var, info


def tahoe_drugs(out, info=None):
    """One row per drug of the design (atlas/effects/keys/drugs.parquet, drug_rank order): drug, targets, moa_fine,
    moa_broad (Tahoe's drug metadata files of atlas/file_index.json 'drug', distinct values joined with ' || '),
    pubchem_cid (the smallest numeric id; '' none) and tahoe_note (''). Deprecated name: it read the e1e107c effects
    index and fell back to drugdose.csv before; no fallback now. info (a dict): filled with the tahoe_annotation
    record."""
    d, _v, rec = _drug_tables(out)
    if info is not None:
        info.update(rec)
    return pd.DataFrame({"drug": d["drug"].astype(object), "targets": d["targets"], "moa_fine": d["moa-fine"],
                         "moa_broad": d["moa-broad"], "pubchem_cid": d["pubchem_cid_first"], "tahoe_note": ""})


# ----------------------------------------------------------------------------- gene matching (2.4.2 - 2.4.6)
def _tokens(g):
    """Per token: Ensembl ids and symbols (lists; symbols upper case for matching)."""
    ens = [_uniq_sorted(_split(x, ";")) for x in g["ensembl_id"]]
    sym = [_split(x, ";") for x in g["symbol"]]
    return ens, sym


def match_hgnc(ens, sym, h):
    """Per token: (step, [record rows]) by the first step of 2.4.2 giving any record (rule hgnc_match_steps); the
    records sorted by HGNC id number; (-1, []) none."""
    by_ens, by_sym, by_prev, by_alias = {}, {}, {}, {}
    for j, (e, s, p, a) in enumerate(zip(h["ensembl_gene_id"], h["symbol"], h["prev_symbol"], h["alias_symbol"])):
        if e:
            by_ens.setdefault(e, set()).add(j)
        if s:
            by_sym.setdefault(s.upper(), set()).add(j)
        for x in _split(p, "|"):
            by_prev.setdefault(x.upper(), set()).add(j)
        for x in _split(a, "|"):
            by_alias.setdefault(x.upper(), set()).add(j)
    num = [_hgnc_num(x) for x in h["hgnc_id"]]
    out = []
    for e, s in zip(ens, sym):
        su = [x.upper() for x in s]
        found = (-1, set())
        for step, hits in ((0, [by_ens.get(x, ()) for x in e]), (1, [by_sym.get(x, ()) for x in su]),
                           (2, [v for v in (by_prev.get(x, ()) for x in su) if len(v) == 1]),
                           (3, [v for v in (by_alias.get(x, ()) for x in su) if len(v) == 1])):
            js = set().union(*hits) if hits else set()
            if js:
                found = (step, js)
                break
        out.append((found[0], sorted(found[1], key=lambda j: (num[j], j))))
    return out


class SymbolIndex:
    """The lookups of symbol_tokens: Tahoe symbols, HGNC approved symbols of matched records, and previous symbols of
    exactly one approved record that are no record's approved symbol."""

    def __init__(self, cols, sym, hg_sym, h=None, rec_tokens=None):
        self.tahoe, self.hgnc, self.prev = {}, {}, {}
        for c, s in zip(cols, sym):
            for x in s:
                self.tahoe.setdefault(x.upper(), set()).add(int(c))
        for c, s in zip(cols, hg_sym):
            if s:
                self.hgnc.setdefault(s.upper(), set()).add(int(c))
        self.rec_tokens = rec_tokens or {}
        if h is not None and len(h):
            approved = {s.upper() for s in h["symbol"] if s}
            prev = {}
            for j, p in enumerate(h["prev_symbol"]):
                for x in _split(p, "|"):
                    prev.setdefault(x.upper(), set()).add(j)
            self.prev = {k: next(iter(v)) for k, v in prev.items() if len(v) == 1 and k not in approved}


def symbol_tokens(name, index):
    """[(col, code)] of every token reached by a gene name (rule symbol_tokens): 0 a Tahoe symbol of the token,
    1 the token's HGNC approved symbol, 2 a previous symbol of exactly one approved record (no record's approved
    symbol) matched to the token; the smallest code per token, cols ascending."""
    u = str(name or "").strip().upper()
    if not u:
        return []
    best = {}
    for code, cs in ((0, index.tahoe.get(u, ())), (1, index.hgnc.get(u, ())),
                     (2, index.rec_tokens.get(index.prev[u], ()) if u in index.prev else ())):
        for c in cs:
            best.setdefault(c, code)
    return sorted(best.items())


def match_coords(ens, sym, hg_ens, hg_sym, gtf):
    """Per token: (step, candidate GTF rows, chosen row or -1) by the first step of 2.4.3 giving rows (rules
    gtf_gene_name_match, ensembl_id_choice): the chosen row has the lowest gene_id (code point), then the lowest
    row."""
    by_id, by_name = {}, {}
    for r, (gid, gn) in enumerate(zip(gtf["gene_id"], gtf["gene_name"])):
        if gid:
            by_id.setdefault(gid, []).append(r)
        if gn:
            by_name.setdefault(gn.upper(), []).append(r)
    gid = gtf["gene_id"].tolist()
    out = []
    for e, s, he, hs in zip(ens, sym, hg_ens, hg_sym):
        res = (-1, [], -1)
        for step, keys, ix in ((0, e, by_id), (1, [he] if he else [], by_id),
                               (2, [x.upper() for x in s], by_name), (3, [hs.upper()] if hs else [], by_name)):
            rows = sorted({r for k in keys for r in ix.get(k, ())})
            if rows:
                res = (step, rows, min(rows, key=lambda r: (gid[r], r)))
                break
        out.append(res)
    return out


def match_uniprot(hg_id, hg_uniprot, sym, u):
    """Per token: (step, [accessions of that step], every accession of every step) by 2.4.4 (rule
    uniprot_gene_name_match)."""
    by_hgnc, by_acc, by_name = {}, {}, {}
    for i, (acc, xh, gp) in enumerate(zip(u["accession"], u["xref_hgnc"], u["gene_primary"])):
        for x in _split(xh, ";"):
            by_hgnc.setdefault(x, set()).add(acc)
        by_acc.setdefault(acc, set()).add(acc)
        if gp.strip():
            by_name.setdefault(gp.strip().upper(), set()).add(acc)
    by_name = {k: v for k, v in by_name.items() if len(v) == 1}
    out = []
    for hid, hu, s in zip(hg_id, hg_uniprot, sym):
        steps = [set(by_hgnc.get(hid, ())) if hid else set(),
                 set().union(*[by_acc.get(a, set()) for a in _split(hu, "|")]) if hu else set(),
                 set().union(*[by_name.get(x.upper(), set()) for x in s]) if s else set()]
        first = next((i for i, v in enumerate(steps) if v), -1)
        out.append((first, sorted(steps[first]) if first >= 0 else [], sorted(set().union(*steps))))
    return out


def _entrez_order(ids):
    return sorted(set(ids), key=lambda x: (_num_key(x), x))


# ----------------------------------------------------------------------------- table writes
def _list_col(offsets, values):
    """A list<int32> column from CSR offsets (n + 1, starting at 0) and values: one Arrow ListArray (two int32
    buffers) instead of a numpy array object per row (memory: 2.7)."""
    import pyarrow as pa
    arr = pa.ListArray.from_arrays(pa.array(np.asarray(offsets, dtype=np.int32)),
                                   pa.array(np.asarray(values, dtype=np.int32)))
    return pd.Series(pd.arrays.ArrowExtensionArray(arr))


def _lists(rows):
    """_list_col of an iterable of int sequences (one per row)."""
    lens, flat = [], []
    for r in rows:
        r = list(r)
        lens.append(len(r))
        flat.extend(r)
    off = np.zeros(len(lens) + 1, dtype=np.int64)
    np.cumsum(np.asarray(lens, dtype=np.int64), out=off[1:])
    return _list_col(off, np.asarray(flat, dtype=np.int32))


def _csr_take(offsets, values, idx):
    """CSR (offsets, values) of the rows idx of a CSR table (rows repeated or reordered)."""
    idx = np.asarray(idx, dtype=np.int64)
    lens = (offsets[idx + 1] - offsets[idx]).astype(np.int64)
    off = np.zeros(len(idx) + 1, dtype=np.int64)
    np.cumsum(lens, out=off[1:])
    pos = np.repeat(offsets[idx].astype(np.int64) - off[:-1], lens) + np.arange(int(off[-1]), dtype=np.int64)
    return off, np.asarray(values)[pos]


def _list_parts(series):
    """(offsets int64, values int32) of a list column (an Arrow-backed column of _list_col, or numpy arrays)."""
    import pyarrow as pa
    if isinstance(series.dtype, pd.ArrowDtype):
        arr = pa.chunked_array(series.array.__arrow_array__()).combine_chunks()
        off = np.asarray(arr.offsets, dtype=np.int64)            # positions in arr.values (a slice keeps them)
        vals = np.asarray(arr.values, dtype=np.int32)
        return off - off[0], vals[off[0]:off[-1]]
    lens = np.fromiter((len(x) for x in series), dtype=np.int64, count=len(series))
    off = np.zeros(len(lens) + 1, dtype=np.int64)
    np.cumsum(lens, out=off[1:])
    vals = np.concatenate([np.asarray(x, dtype=np.int32) for x in series]) if len(series) else np.zeros(0, np.int32)
    return off, vals.astype(np.int32)


def _str_col(values):
    """A text column held as one Arrow buffer (pandas 'str'), from a pyarrow array or a list of str."""
    import pyarrow as pa
    arr = values if isinstance(values, (pa.Array, pa.ChunkedArray)) else pa.array(list(values), type=pa.string())
    return arr.to_pandas() if len(arr) else pd.Series([], dtype=object)


def _arrow_lists(df):
    import pyarrow as pa
    return [c for c in df.columns
            if isinstance(df[c].dtype, pd.ArrowDtype) and pa.types.is_list(df[c].dtype.pyarrow_dtype)]


def _write(df, out, rel):
    """common.write_table; a table with Arrow list columns (_list_col) or Arrow text columns is checked the same way
    (schema.validate_frame, the list columns by their Arrow value type) and written through pyarrow (text as 'string',
    lists with the pandas metadata of an object list column) to a temporary file and common.replace_file; an empty
    table with a declared list column is checked by schema.validate_frame (an empty object column has dtype "empty",
    request reference--4) and written with the declared Arrow types the same way (pandas would write an empty object
    column as Arrow null)."""
    from . import schema
    lists = _arrow_lists(df)
    if lists or any(isinstance(df[c].dtype, pd.StringDtype) for c in df.columns):
        _write_arrow(df, out, rel, lists)
        return
    spec = common._spec_or_raise(rel)
    if len(df) or not any(c.dtype.startswith("list<") for c in spec.columns):
        common.write_table(df, out, rel)
        return
    import pyarrow as pa
    probs = schema.validate_frame(df, spec)
    if probs:
        raise schema.SchemaError(f"{rel}: " + "; ".join(probs))
    types = {"string": pa.string(), "bool": pa.bool_(), "json": pa.string()}
    fields = []
    for c in spec.columns:
        if c.dtype.startswith("list<"):
            fields.append(pa.field(c.name, pa.list_(pa.from_numpy_dtype(np.dtype(c.dtype[5:-1])))))
        elif c.dtype in types:
            fields.append(pa.field(c.name, types[c.dtype]))
        else:
            fields.append(pa.field(c.name, pa.from_numpy_dtype(np.dtype(c.dtype))))
    _write_parquet_table(pa.Table.from_pylist([], schema=pa.schema(fields)), out, rel)


def _write_parquet_table(tbl, out, rel):
    import pyarrow.parquet as pq
    path = os.path.join(out, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    try:
        pq.write_table(tbl, tmp)
        replace_file(tmp, path)
    finally:
        _drop(tmp)


def _write_arrow(df, out, rel, lists):
    import pyarrow as pa
    from . import schema
    spec = common._spec_or_raise(rel)
    chk = {}
    probs = []
    for c in lists:
        typ = df[c].dtype.pyarrow_dtype.value_type
        decl = next((x.dtype for x in spec.columns if x.name == c), "")
        if decl and decl != f"list<{typ}>":
            probs.append(f"column {c}: dtype list<{typ}>, declared {decl}")
        proxy = np.full(len(df), None, dtype=object)
        if len(df):
            proxy[0] = np.zeros(1, dtype=np.dtype(str(typ)))
        chk[c] = proxy
    probs += [p for p in schema.validate_frame(df.assign(**chk), spec)       # list columns checked by Arrow type
              if not any(p.startswith(f"column {c}: dtype string, declared list<") for c in lists)]
    if probs:
        raise schema.SchemaError(f"{rel}: " + "; ".join(probs))
    tbl = pa.Table.from_pandas(df, preserve_index=False)
    meta = json.loads(tbl.schema.metadata[b"pandas"])
    for c in meta.get("columns", []):
        if c.get("name") in lists:
            c.update(pandas_type=f"list[{df[c['name']].dtype.pyarrow_dtype.value_type}]", numpy_type="object",
                     metadata=None)
    fields = [pa.field(f.name, pa.string()) if pa.types.is_large_string(f.type) else f for f in tbl.schema]
    tbl = tbl.cast(pa.schema(fields)).replace_schema_metadata(
        {**tbl.schema.metadata, b"pandas": json.dumps(meta).encode()})
    _write_parquet_table(tbl, out, rel)


def _frame(cols):
    """A DataFrame from (name, values, dtype) triples; dtype None: a pandas Series with an extension dtype (Arrow
    lists, Arrow text) is kept as it is, values that are all text become one Arrow text column ('str'), anything else
    stays objects."""
    data = {}
    for name, vals, dt in cols:
        if dt is None and isinstance(vals, pd.Series) and isinstance(vals.dtype, (pd.ArrowDtype, pd.StringDtype)):
            data[name] = vals.reset_index(drop=True)
            continue
        if dt is None:
            ser = pd.Series(list(vals), dtype=object)
            if len(ser) and pd.api.types.infer_dtype(ser, skipna=False) == "string":
                ser = ser.astype("str")
            data[name] = ser
            continue
        data[name] = pd.Series(np.asarray(vals, dtype=dt), dtype=dt)
    return pd.DataFrame(data)


# ----------------------------------------------------------------------------- gene tables (2.5)
def _gene_tables(g, h, gtf, prots, u, ncbi):
    """genes, token_ensembl_ids, gtf_genes and hgnc_symbols frames, the symbol index, and the per-token match codes
    (for sources.json 'matched'). Sources that failed are None: their columns are '' / 0 / -1."""
    n = len(g)
    cols = g["col"].astype(int).tolist()
    ens, sym = _tokens(g)
    hh = h if h is not None else pd.DataFrame({c: pd.Series([], dtype=object) for c in (
        "hgnc_id", "symbol", "name", "locus_group", "locus_type", "location", "alias_symbol", "prev_symbol",
        "gene_group", "gene_group_id", "entrez_id", "ensembl_gene_id", "uniprot_ids")})
    hm = match_hgnc(ens, sym, hh)
    rec_tokens = {}
    for c, (_s, js) in zip(cols, hm):
        for j in js:
            rec_tokens.setdefault(j, set()).add(c)
    first = [js[0] if js else -1 for _s, js in hm]

    def hf(field):
        v = hh[field].tolist() if len(hh) else []
        return ["" if j < 0 else v[j] for j in first]
    hg_sym, hg_ens = hf("symbol"), hf("ensembl_gene_id")
    idx = SymbolIndex(cols, sym, hg_sym, hh, rec_tokens)
    # coordinates
    gg = gtf if gtf is not None else pd.DataFrame({"gene_id": pd.Series([], dtype=object),
                                                   "gene_name": pd.Series([], dtype=object)})
    cm = match_coords(ens, sym, hg_ens, hg_sym, gg)
    gid_rows = gg["gene_id"].value_counts().to_dict() if len(gg) else {}

    def gv(field, r, empty):
        return gg[field].iat[r] if r >= 0 else empty
    # UniProt
    uu = u if u is not None else pd.DataFrame({c: pd.Series([], dtype=object) for c in (
        "accession", "xref_hgnc", "gene_primary", "protein_names", "protein_name", "cc_function", "function",
        "xref_geneid")})
    um = match_uniprot(hf("hgnc_id"), hf("uniprot_ids"), sym, uu)
    upos = {a: i for i, a in enumerate(uu["accession"])}
    hg_entrez = hf("entrez_id")
    nc = ncbi if ncbi is not None else pd.Series([], dtype=object)
    up_rows = [upos[ac[0]] if ac else -1 for _s, ac, _a in um]

    def uv(field, i):
        return uu[field].iat[i] if i >= 0 else ""
    entrez_ids, entrez_id = [], []
    for he, i in zip(hg_entrez, up_rows):
        ids = _entrez_order(([he] if he else []) + _split(uv("xref_geneid", i), ";"))
        entrez_ids.append(ids)
        entrez_id.append(he if he else (ids[0] if ids else ""))
    # tokens whose Tahoe symbol list holds the token's first symbol (any position; = symbol_tokens code 0)
    n_same = [len(idx.tahoe.get(s[0].upper(), ())) if s else 0 for s in sym]
    nrec_tok = [len(rec_tokens.get(j, ())) if j >= 0 else 0 for j in first]
    chosen = [c[2] for c in cm]
    genes = _frame([
        ("col", cols, np.int32), ("token_id", g["token_id"], np.int64), ("symbol", g["symbol"], None),
        ("ensembl_ids", [";".join(e) for e in ens], None), ("n_ensembl_ids", [len(e) for e in ens], np.int16),
        ("hgnc_id", hf("hgnc_id"), None),
        ("hgnc_ids", [";".join(hh["hgnc_id"].iat[j] for j in js) for _s, js in hm], None),
        ("n_hgnc_records", [len(js) for _s, js in hm], np.int16), ("hgnc_matched_by", [s for s, _j in hm], np.int8),
        ("hgnc_record_n_tokens", nrec_tok, np.int16), ("hgnc_symbol", hg_sym, None), ("hgnc_name", hf("name"), None),
        ("locus_group", hf("locus_group"), None), ("locus_type", hf("locus_type"), None),
        ("location", hf("location"), None), ("aliases", hf("alias_symbol"), None),
        ("prev_symbols", hf("prev_symbol"), None), ("gene_groups", hf("gene_group"), None),
        ("gene_group_ids", hf("gene_group_id"), None), ("hgnc_ensembl", hg_ens, None),
        ("hgnc_uniprot", hf("uniprot_ids"), None), ("hgnc_entrez", hg_entrez, None),
        ("gtf_gene_id", [gv("gene_id", r, "") for r in chosen], None),
        ("chrom", [gv("chrom", r, "") for r in chosen], None),
        ("start", [gv("start", r, 0) for r in chosen], np.int64), ("end", [gv("end", r, 0) for r in chosen], np.int64),
        ("strand", [gv("strand", r, 0) for r in chosen], np.int8),
        ("biotype", [gv("gene_biotype", r, "") for r in chosen], None),
        ("primary_chrom", [gv("chrom", r, "") in PRIMARY_CHROMS for r in chosen], bool),
        ("coords_matched_by", [c[0] for c in cm], np.int8), ("coords_n_candidates", [len(c[1]) for c in cm], np.int16),
        ("gtf_rows_for_gene_id", [gid_rows.get(gv("gene_id", r, ""), 0) if r >= 0 else 0 for r in chosen], np.int16),
        ("uniprot", [ac[0] if ac else "" for _s, ac, _a in um], None),
        ("uniprot_all", [";".join(a) for _s, _ac, a in um], None),
        ("uniprot_matched_by", [s for s, _ac, _a in um], np.int8),
        ("protein_name", [uv("protein_name", i) for i in up_rows], None),
        ("protein_names_full", [uv("protein_names", i) for i in up_rows], None),
        ("function", [uv("function", i) for i in up_rows], None),
        ("function_full", [uv("cc_function", i) for i in up_rows], None),
        ("function_chars", [len(uv("cc_function", i)) for i in up_rows], np.int32),
        ("entrez_id", entrez_id, None), ("entrez_ids", [";".join(x) for x in entrez_ids], None),
        ("n_entrez_ids", [len(x) for x in entrez_ids], np.int16),
        ("ncbi_summary", [str(nc.get(e, "")) if e else "" for e in entrez_id], None),
        ("n_tokens_same_symbol", n_same, np.int16), ("flag_ids", [""] * n, None)])
    # token_ensembl_ids
    hg_by_ens = hh["ensembl_gene_id"][hh["ensembl_gene_id"] != ""].value_counts().to_dict() if len(hh) else {}
    tok_by_ens = pd.Series([e for es in ens for e in es], dtype=object).value_counts().to_dict()
    tc, tp, te = [], [], []
    for c, es in zip(cols, ens):
        for p, e in enumerate(es):
            tc.append(c)
            tp.append(p)
            te.append(e)
    tokids = _frame([("col", tc, np.int32), ("position", tp, np.int16), ("ensembl_id", te, None),
                     ("n_gtf_gene_rows", [gid_rows.get(e, 0) for e in te], np.int16),
                     ("n_hgnc_records", [hg_by_ens.get(e, 0) for e in te], np.int16),
                     ("n_tokens_with_id", [tok_by_ens.get(e, 0) for e in te], np.int16)])
    # gtf_genes
    by_ens_tok = {}
    for c, es, he in zip(cols, ens, hg_ens):
        for e in es:
            by_ens_tok.setdefault(e, set()).add(c)
    gtf_tab = None
    if gtf is not None:
        gids = gtf["gene_id"].tolist()
        gtf_tab = _frame([
            ("gtf_row", np.arange(len(gtf)), np.int32), ("gene_id", gids, None),
            ("gene_name", gtf["gene_name"], None), ("gene_biotype", gtf["gene_biotype"], None),
            ("chrom", gtf["chrom"], None), ("start", gtf["start"], np.int64), ("end", gtf["end"], np.int64),
            ("strand", gtf["strand"], np.int8), ("primary_chrom", gtf["chrom"].isin(PRIMARY_CHROMS), bool),
            ("n_rows_same_gene_id", [gid_rows.get(x, 0) for x in gids], np.int16),
            ("cols", _lists(sorted(by_ens_tok.get(x, ())) for x in gids), None),
            ("cols_by_name", _lists(sorted(c for c, _k in symbol_tokens(x, idx)) for x in gtf["gene_name"]), None)])
    # hgnc_symbols
    hs_tab = None
    if h is not None:
        appr = {}
        recs = []
        for j, (hid, s, p, a) in enumerate(zip(hh["hgnc_id"], hh["symbol"], hh["prev_symbol"], hh["alias_symbol"])):
            for kind, vals in ((0, [s] if s else []), (1, _split(p, "|")), (2, _split(a, "|"))):
                for pos, v in enumerate(vals):
                    recs.append((_hgnc_num(hid), hid, kind, pos, v, j))
            if s:
                appr.setdefault(s.upper(), set()).add(j)
        recs.sort(key=lambda r: (r[0], r[1], r[2], r[3]))
        same = pd.Series([(r[2], r[4].upper()) for r in recs], dtype=object)
        cnt = {}
        for r in recs:
            cnt.setdefault((r[2], r[4].upper()), set()).add(r[5])
        hs_tab = _frame([
            ("hgnc_id", [r[1] for r in recs], None), ("kind", [r[2] for r in recs], np.int8),
            ("position", [r[3] for r in recs], np.int16), ("symbol", [r[4] for r in recs], None),
            ("n_records_same_kind", [len(cnt[k]) for k in same], np.int16),
            ("approved_elsewhere", [bool(appr.get(r[4].upper(), set()) - {r[5]}) for r in recs], bool),
            ("cols", _lists(sorted(rec_tokens.get(r[5], ())) for r in recs), None)])
    matched = {"hgnc": _codes([s for s, _j in hm]), "coords": _codes([c[0] for c in cm]),
               "uniprot": _codes([s for s, _a, _b in um])}
    ctx = {"ens": ens, "sym": sym, "hg_ens": hg_ens, "rec_tokens": rec_tokens, "first": first, "cols": cols}
    return genes, tokids, gtf_tab, hs_tab, idx, matched, ctx


def _codes(values):
    vc = pd.Series(list(values), dtype=np.int64).value_counts()
    return {str(int(k)): int(v) for k, v in sorted(vc.items())}


# ----------------------------------------------------------------------------- gene sets (2.4.8)
def _hgnc_group_sets(h, rec_tokens):
    """[(name, id, [(listed symbol, [(col, code)])])] of the HGNC gene groups in record order, and the HGNC ids of
    the records whose gene_group and gene_group_id lists differ in length (skipped)."""
    sets, skipped = {}, []
    for j, (hid, s, gn, gi) in enumerate(zip(h["hgnc_id"], h["symbol"], h["gene_group"], h["gene_group_id"])):
        names, ids = _split(gn, "|"), _split(gi, "|")
        if len(names) != len(ids):
            skipped.append(hid)
            continue
        for nm, i in zip(names, ids):
            sets.setdefault((nm, i), []).append((s, [(c, 1) for c in sorted(rec_tokens.get(j, ()))]))
    return [(k[0], k[1], v) for k, v in sets.items()], skipped


def _set_tables(gmts, h, idx, rec_tokens):
    """gene_set_index and gene_set_members frames, the skipped HGNC group records and the source id field of each set
    (hallmark: its URL field; for the legacy unit). gmts: [(source, sets or None)] in source order; h the HGNC table
    or None. The members are placed set by set into flat arrays (the list columns are Arrow lists)."""
    from array import array
    heads = []
    for order, (src, sets) in enumerate(gmts):
        for pos, (name, sid, members) in enumerate(sets or []):
            heads.append((order, src, name, "" if src == "hallmark" else sid, pos, members, sid))
    skipped = []
    if h is not None:
        grp, skipped = _hgnc_group_sets(h, rec_tokens)
        for pos, (name, gid, members) in enumerate(grp):
            heads.append((len(gmts), "hgnc_group", name, gid, pos, members, gid))
    heads.sort(key=lambda s: (s[0], s[2], s[3], s[4]))
    ix = {k: [] for k in ("set_id", "source", "set_name", "set_source_id", "n_listed", "n_present", "n_unplaced")}
    m_set, m_idx, m_sym, m_len, placed = array("i"), array("i"), [], array("q"), array("b")
    m_cols, m_by = array("i"), array("i")
    for sid, (_o, src, name, ssid, _p, members, _r) in enumerate(heads):
        present = set()
        unplaced = 0
        for mi, m in enumerate(members):
            sym, hits = m if isinstance(m, tuple) else (m, symbol_tokens(m, idx))     # HGNC groups come placed
            present.update(c for c, _k in hits)
            unplaced += 0 if hits else 1
            m_set.append(sid)
            m_idx.append(mi)
            m_sym.append(sym)
            m_len.append(len(hits))
            m_cols.extend(c for c, _k in hits)
            m_by.extend(k for _c, k in hits)
            placed.append(1 if hits else 0)
        for k, v in (("set_id", sid), ("source", src), ("set_name", name), ("set_source_id", ssid),
                     ("n_listed", len(members)), ("n_present", len(present)), ("n_unplaced", unplaced)):
            ix[k].append(v)
    index = _frame([("set_id", ix["set_id"], np.int32), ("source", ix["source"], None),
                    ("set_name", ix["set_name"], None), ("set_source_id", ix["set_source_id"], None),
                    ("n_listed", ix["n_listed"], np.int32), ("n_present", ix["n_present"], np.int32),
                    ("n_unplaced", ix["n_unplaced"], np.int32)])
    off = np.zeros(len(m_len) + 1, dtype=np.int64)
    np.cumsum(np.frombuffer(m_len, dtype=np.int64) if len(m_len) else np.zeros(0, np.int64), out=off[1:])
    i32 = (lambda a: np.frombuffer(a, dtype=np.int32) if len(a) else np.zeros(0, np.int32))
    members = _frame([("set_id", i32(m_set), np.int32), ("member_index", i32(m_idx), np.int32),
                      ("listed_symbol", m_sym, None), ("cols", _list_col(off, i32(m_cols)), None),
                      ("cols_matched_by", _list_col(off, i32(m_by)), None),
                      ("placed", np.frombuffer(placed, dtype=np.int8).astype(bool) if len(placed) else [], bool)])
    return index, members, skipped, [s[6] for s in heads]


# ----------------------------------------------------------------------------- STRING (2.4.9)
def place_string_proteins(info_path, prots, tok_by_gene, idx, extra_ids=()):
    """string_proteins frame (rule string_protein_placement): every protein of the info file in file order; its
    Ensembl gene from the GTF CDS rows; tokens through that gene, else through preferred_name (symbol_tokens). The
    proteins of the links file that the info file lacks (extra_ids, in the order of their first line) follow, with
    preferred_name '' (2.4.9: every link is written, so every protein of a link has a row)."""
    info = pd.read_csv(info_path, sep="\t", usecols=[0, 1], dtype=str, keep_default_na=False)
    info.columns = ["sid", "name"]
    sids = info["sid"].astype(str).tolist() + [str(x) for x in extra_ids]
    names = info["name"].astype(str).tolist() + [""] * len(extra_ids)
    p2g = dict(zip(prots["protein_id"], prots["gene_id"])) if prots is not None and len(prots) else {}
    gene = [p2g.get(s.split(".", 1)[1] if "." in s else s, "") for s in sids]
    cols, by = [], []
    for gid, nm in zip(gene, names):
        c = sorted(tok_by_gene.get(gid, ())) if gid else []
        if c:
            cols.append(c)
            by.append(0)
            continue
        c = [x for x, _k in symbol_tokens(nm, idx)]
        cols.append(c)
        by.append(1 if c else -1)
    return _frame([("protein", np.arange(len(sids)), np.int32), ("string_protein_id", sids, None),
                   ("preferred_name", names, None), ("ensembl_gene_id", gene, None), ("cols", _lists(cols), None),
                   ("placed_by", by, np.int8)])


_LO, _HI, _SC = 41, 16, 32768          # string_links key: lo << 41 | hi << 16 | (score + 32768) in one int64


class _Grow:
    """An int64 array filled block by block: one buffer of the expected size (grown by doubling when exceeded), so the
    blocks are not held twice."""

    def __init__(self, cap):
        self.a = np.empty(max(int(cap or 0), 1 << 16), dtype=np.int64)
        self.n = 0

    def add(self, x):
        end = self.n + len(x)
        if end > len(self.a):
            b = np.empty(max(end, 2 * len(self.a)), dtype=np.int64)
            b[:self.n] = self.a[:self.n]
            self.a = b
        self.a[self.n:end] = x
        self.n = end

    def array(self):
        a, self.a = self.a, None
        return a[:self.n]


def _group_last(k, shift):
    """Positions of the last element of each run of equal k >> shift in a sorted int64 array (computed in slices)."""
    n = len(k)
    last = np.empty(n, dtype=bool)
    step = 1 << 20
    for i in range(0, max(n - 1, 0), step):
        j = min(i + step, n - 1)
        np.not_equal(k[i + 1:j + 1] >> shift, k[i:j] >> shift, out=last[i:j])
    if n:
        last[n - 1] = True
    return np.flatnonzero(last)


def string_links(links_path, protein_ids, memory_gb, bad=None, n_lines_hint=None):
    """(string_links frame, lines read, the ids of the proteins of the links file that protein_ids lacks, in the
    order of their first line): every link (protein_a < protein_b) with the largest combined_score of its file lines
    and the number of lines (2.4.9). A protein the info file lacks gets the next index after the info rows, so every
    line is part of a link. Lines are read in blocks of STRING_BLOCK_ROWS (fewer with little memory) and each is held
    as one int64 (lower index, higher index, score) until one in-place sort; a line with another number of fields
    goes to bad."""
    import pyarrow as pa
    import pyarrow.compute as pc
    known = pa.array([str(x) for x in protein_ids], type=pa.string())
    n_known = len(known)
    block = common.chunk_size(memory_gb, STRING_ROW_HOLD, STRING_BLOCK_ROWS, share=0.1, floor=1000) or 1
    extra = {}
    keys = _Grow(n_lines_hint if n_lines_hint else os.path.getsize(links_path) // STRING_GZ_BYTES_PER_LINE)
    n_read = 0
    cols = {"protein1": pa.string(), "protein2": pa.string(), "combined_score": pa.int32()}
    for t in _csv_batches(links_path, " ", cols, block, STRING_LINE_BYTES, bad):
        n = t.num_rows
        n_read += n
        c1, c2 = t.column("protein1").combine_chunks(), t.column("protein2").combine_chunks()
        i1 = np.asarray(pc.index_in(c1, value_set=known).fill_null(-1), dtype=np.int64)
        i2 = np.asarray(pc.index_in(c2, value_set=known).fill_null(-1), dtype=np.int64)
        unk = np.flatnonzero((i1 < 0) | (i2 < 0))
        if len(unk):                    # proteins not in the info file: indices after it, in first-line order
            both = pa.concat_arrays([c1, c2])
            seq = np.empty(2 * len(unk), dtype=np.int64)
            seq[0::2], seq[1::2] = unk, unk + n
            cand = both.take(pa.array(seq))
            cand = cand.filter(pc.invert(pc.is_in(cand, value_set=known)))
            for x in pc.unique(cand).to_pylist():
                extra.setdefault(x, n_known + len(extra))
            ev = pa.array(list(extra), type=pa.string())
            for i, c in ((i1, c1), (i2, c2)):
                m = i < 0
                if m.any():
                    i[m] = np.asarray(pc.index_in(c.filter(pa.array(m)), value_set=ev), dtype=np.int64) + n_known
        sc = t.column("combined_score").combine_chunks()
        if sc.null_count:
            raise ValueError("a STRING line without combined_score")
        sc = np.asarray(sc, dtype=np.int64)
        if len(sc) and (sc.min() < -_SC or sc.max() >= _SC):
            raise ValueError("a combined_score outside the int16 range")
        lo, hi = np.minimum(i1, i2), np.maximum(i1, i2)
        keys.add((lo << _LO) | (hi << _HI) | (sc + _SC))
        del t, c1, c2, i1, i2, lo, hi, sc
    if n_known + len(extra) >= 1 << (_LO - _HI - 3):
        raise ValueError(f"{n_known + len(extra):,} STRING proteins: more than the link key holds")
    _release_arrow()
    k = keys.array()
    k.sort()
    last = _group_last(k, _HI)                     # the last line of a link holds its largest score
    top = k[last]
    del k
    nrows = np.diff(last, prepend=-1)
    del last
    d = pd.DataFrame({"protein_a": (top >> _LO).astype(np.int32),
                      "protein_b": ((top >> _HI) & ((1 << (_LO - _HI)) - 1)).astype(np.int32),
                      "combined_score": ((top & 0xFFFF) - _SC).astype(np.int16),
                      "n_directed_rows": nrows.astype(np.int8)})
    return d, n_read, list(extra)


def _release_arrow():
    """Returns the freed memory of the Arrow pool to the system (after a file read through pyarrow)."""
    try:
        import pyarrow as pa
        pa.default_memory_pool().release_unused()
    except (ImportError, AttributeError):
        pass


def _trim():
    """Returns freed memory to the system between phases: the Arrow pool's unused memory and, on Linux with glibc,
    the free pages of the C heap (malloc_trim), so the next phase starts from the memory its inputs hold."""
    import gc
    gc.collect()
    _release_arrow()
    if sys.platform.startswith("linux"):
        try:
            import ctypes
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except (OSError, AttributeError):
            pass


# ----------------------------------------------------------------------------- Compara (2.4.10)
def _gene_cols(names, tok_by_gene):
    """CSR (offsets, cols) of the tokens of each gene id of names."""
    lens = np.fromiter((len(tok_by_gene.get(g, ())) for g in names), dtype=np.int64, count=len(names))
    off = np.zeros(len(names) + 1, dtype=np.int64)
    np.cumsum(lens, out=off[1:])
    vals = np.fromiter((c for g in names for c in sorted(tok_by_gene.get(g, ()))), dtype=np.int32, count=int(off[-1]))
    return off, vals


def compara_pairs(path, tok_by_gene, memory_gb=4.0):
    """(compara_pairs frame, rows read, rows not written, their ids): one row per (gene_a < gene_b) of the human
    paralogue rows, identities of both sides, homology types, rows, and the tokens of both genes (2.4.10). A row whose
    two gene ids are equal is no pair: counted and its gene id named, as is a line with another number of fields
    (its text). The rows are held as int32 gene ranks, int16 type ranks and float32 identities."""
    import pyarrow as pa
    bad = []
    gnames, ra, rb, tnames, tr, iden = read_compara(path, memory_gb, bad)
    n_read = len(ra)
    if len(tnames) > 62:
        raise ValueError(f"{len(tnames)} homology types: more than the type mask holds")
    self_rows = ra == rb
    n_skip = int(self_rows.sum()) + len(bad)
    skipped = [gnames[int(i)] for i in np.unique(ra[self_rows])] + [f"line: {x}" for x in bad]
    keep = ~self_rows
    ra, rb, tr, iden = ra[keep], rb[keep], tr[keep], iden[keep]
    sw = ra > rb
    lo, hi = np.where(sw, rb, ra).astype(np.int64), np.where(sw, ra, rb).astype(np.int64)
    del ra, rb
    key = lo * max(len(gnames), 1) + hi
    o = np.argsort(key, kind="stable")
    key = key[o]
    st = np.flatnonzero(np.append(True, key[1:] != key[:-1])) if len(key) else np.zeros(0, dtype=np.int64)
    del key
    if len(st):
        ab = np.fmax.reduceat(np.where(sw, np.float32(np.nan), iden)[o], st)
        ba = np.fmax.reduceat(np.where(sw, iden, np.float32(np.nan))[o], st)
        mask = np.bitwise_or.reduceat(np.left_shift(np.int64(1), tr.astype(np.int64))[o], st)
        nrows = np.diff(np.append(st, len(o)))
        lo, hi = lo[o[st]], hi[o[st]]
    else:
        ab = ba = np.zeros(0, dtype=np.float32)
        mask = nrows = np.zeros(0, dtype=np.int64)
        lo = hi = np.zeros(0, dtype=np.int64)
    del o, sw, tr, iden
    um, inv = np.unique(mask, return_inverse=True)
    texts = ["|".join(tnames[j] for j in range(len(tnames)) if (int(m) >> j) & 1) for m in um]
    gn = pa.array(gnames, type=pa.string())
    off, vals = _gene_cols(gnames, tok_by_gene)
    oa, va = _csr_take(off, vals, lo)
    ob, vb = _csr_take(off, vals, hi)
    out = _frame([("gene_a", _str_col(gn.take(pa.array(lo))), None), ("gene_b", _str_col(gn.take(pa.array(hi))), None),
                  ("identity_ab", ab, np.float32), ("identity_ba", ba, np.float32),
                  ("homology_types", _str_col(pa.array(texts, type=pa.string()).take(pa.array(inv.ravel()))), None),
                  ("n_rows", nrows, np.int16), ("cols_a", _list_col(oa, va), None),
                  ("cols_b", _list_col(ob, vb), None)])
    return out, n_read, n_skip, skipped


# ----------------------------------------------------------------------------- drugs and ChEMBL tables (2.4.7)
_FIELD = {"pref_name": 0, "synonym": 1}


def _snapshot_index(snap):
    """(PubChem CID -> (InChIKey, structure molecule ids), looked-up text (upper) -> {field code: molecule ids}) of a
    ChEMBL snapshot; both label-free lookups (the drug label of a snapshot entry is not read)."""
    by_cid, by_text = {}, {}
    for d in (snap or {}).get("drugs") or []:
        cid = str(d.get("pubchem_cid") or "")
        if cid:
            ik, ids = by_cid.get(cid, ("", set()))
            k2 = str(d.get("inchikey") or "")
            by_cid[cid] = (min([x for x in (ik, k2) if x], default=""), ids | set(d.get("structure_ids") or []))
        hits = [(h.get("text", ""), h) for h in d.get("names") or []]
        hits += [(p.get("text", ""), h) for p in d.get("parts") or [] for h in p.get("hits") or []]
        for text, h in hits:
            f = _FIELD.get(str(h.get("field", "")), 1)
            by_text.setdefault(str(text).upper(), {}).setdefault(f, set()).update(h.get("ids") or [])
    return by_cid, by_text


def _candidates(label, cid, snap, by_cid, by_text, by_ik14):
    """Candidate rows of one drug in the choice order: (rank, field, parent, molecule, text, route, name_rule)."""
    mols = (snap or {}).get("molecules") or {}

    def par(m):
        return str((mols.get(m) or {}).get("parent") or m)
    rows = []
    ik, sids = by_cid.get(cid, ("", set())) if cid else ("", set())
    for m in sids:
        rows.append((0, 2, par(m), m, ik, 0, -1))
    if ik:
        for m in by_ik14.get(ik[:14], ()):
            if m not in sids and str((mols.get(m) or {}).get("inchikey") or "") != ik:
                rows.append((1, 3, par(m), m, ik[:14], 0, -1))
    looks = [(code, v) for code, v in name_variants(label)] + [(NAME_RULE_PART, p) for p in combination_parts(label)]
    for code, v in looks:
        for f, ids in sorted((by_text.get(v.upper()) or {}).items()):
            for m in ids:
                rows.append((2 + code, f, par(m), m, v, 1, code))
    rows = list(dict.fromkeys(rows))
    rows.sort(key=lambda r: (r[0], r[1], _num_key(r[2]), r[2], _num_key(r[3]), r[3], r[4]))
    return rows


def _drug_frames(d, snap, h, idx):
    """drugs.parquet, chembl_candidates, chembl_molecules and chembl_drug_targets frames and the drug flag inputs."""
    by_cid, by_text = _snapshot_index(snap)
    mols = (snap or {}).get("molecules") or {}
    by_ik14 = {}
    for m, rec in mols.items():
        k = str(rec.get("inchikey") or "")
        if k:
            by_ik14.setdefault(k[:14], set()).add(m)
    acc_sym = {}
    if h is not None:
        for s, us in zip(h["symbol"], h["uniprot_ids"]):
            for a in _split(us, "|"):
                if s:
                    acc_sym.setdefault(a, set()).add(s)
    cand = {k: [] for k in ("drug_rank", "candidate", "route", "name_rule", "field", "text", "molecule_chembl_id",
                            "parent_chembl_id", "chosen")}
    tg = {k: [] for k in ("drug_rank", "record", "parent_chembl_id", "parent_chosen", "mec_id", "moa_text",
                          "action_type", "target_chembl_id", "target_pref_name", "target_type", "target_organism",
                          "human", "accessions", "target_symbols", "target_cols", "direct_interaction",
                          "binding_site", "refs", "n_refs")}
    recs_by_parent = {}
    for pos, x in enumerate((snap or {}).get("mechanisms") or []):
        recs_by_parent.setdefault(str(x.get("parent") or ""), []).append((pos, x))
    targets = (snap or {}).get("targets") or {}
    per = {k: [] for k in ("chembl_parent", "chembl_choice_rule", "n_chembl_candidates", "n_chembl_parents",
                           "chembl_pref_name", "chembl_molecule_type", "chembl_max_phase", "inchikey",
                           "structure_candidate", "name_candidate", "n_structure_parents", "n_name_parents")}
    for r, label, cid in zip(d["drug_rank"], d["drug"], d["pubchem_cid_first"]):
        rows = _candidates(label, cid, snap, by_cid, by_text, by_ik14)
        chosen = rows[0][2] if rows else ""
        porder = list(dict.fromkeys(x[2] for x in rows))
        for i, x in enumerate(rows):
            for k, v in zip(("drug_rank", "candidate", "route", "name_rule", "field", "text", "molecule_chembl_id",
                             "parent_chembl_id", "chosen"), (r, i, x[5], x[6], x[1], x[4], x[3], x[2], x[2] == chosen)):
                cand[k].append(v)
        rec_i = 0
        for p in porder:
            for pos, x in sorted(recs_by_parent.get(p, ()), key=lambda t: (int(t[1].get("mec_id") or -1), t[0])):
                t = targets.get(str(x.get("target") or "")) or {}
                accs = sorted({str(c.get("accession") or "") for c in t.get("components") or []} - {""})
                syms = sorted({s for a in accs for s in acc_sym.get(a, ())})
                tc = sorted({c for s in syms for c, _k in symbol_tokens(s, idx)})
                refs = [str(z) for z in (x.get("ref_ids") if x.get("ref_ids") is not None else x.get("refs") or [])]
                org = str(t.get("organism") or "")
                for k, v in (("drug_rank", r), ("record", rec_i), ("parent_chembl_id", p),
                             ("parent_chosen", p == chosen), ("mec_id", int(x.get("mec_id") or -1)),
                             ("moa_text", str(x.get("mechanism_of_action") or "")),
                             ("action_type", str(x.get("action_type") or "")),
                             ("target_chembl_id", str(x.get("target") or "")),
                             ("target_pref_name", str(t.get("pref_name") or "")),
                             ("target_type", str(t.get("type") or "")), ("target_organism", org),
                             ("human", org == "Homo sapiens"), ("accessions", ";".join(accs)),
                             ("target_symbols", ";".join(syms)), ("target_cols", np.asarray(tc, dtype=np.int32)),
                             ("direct_interaction", _meta_text(x.get("direct_interaction"))),
                             ("binding_site", str(x.get("binding_site_comment") or "")), ("refs", "|".join(refs)),
                             ("n_refs", len(refs))):
                    tg[k].append(v)
                rec_i += 1
        pm = mols.get(chosen) or {}
        sp = list(dict.fromkeys(x[2] for x in rows if x[5] == 0))
        npar = list(dict.fromkeys(x[2] for x in rows if x[5] == 1))
        for k, v in (("chembl_parent", chosen), ("chembl_choice_rule", rows[0][0] if rows else -1),
                     ("n_chembl_candidates", len(rows)), ("n_chembl_parents", len(porder)),
                     ("chembl_pref_name", str(pm.get("pref_name") or "")),
                     ("chembl_molecule_type", str(pm.get("type") or "")),
                     ("chembl_max_phase", pd.to_numeric(pm.get("max_phase"), errors="coerce") if pm else np.nan),
                     ("inchikey", by_cid.get(cid, ("", set()))[0] if cid else ""),
                     ("structure_candidate", next((i for i, x in enumerate(rows) if x[5] == 0), -1)),
                     ("name_candidate", next((i for i, x in enumerate(rows) if x[5] == 1), -1)),
                     ("n_structure_parents", len(sp)), ("n_name_parents", len(npar))):
            per[k].append(v)
        per.setdefault("_disjoint", []).append(bool(sp) and bool(npar) and not set(sp) & set(npar))
    meta = list(DRUG_META_COLUMNS[1:])
    cf = [cation_first(x) for x in d["drug"]]
    drugs = _frame([("drug_rank", d["drug_rank"], np.int32), ("drug", d["drug"], None),
                    ("is_vehicle", d["is_vehicle"], bool), *[(c, d[c], None) for c in meta],
                    ("n_metadata_rows", d["n_metadata_rows"], np.int16),
                    ("name_without_bracket_suffix", [name_without_bracket_suffix(x) for x in d["drug"]], None),
                    ("salt_words_removed", [salt_words_removed(x) for x in d["drug"]], None),
                    ("cation_first", cf, None),
                    ("combination_parts", [";".join(combination_parts(x)) for x in d["drug"]], None),
                    ("chembl_parent", per["chembl_parent"], None),
                    ("chembl_choice_rule", per["chembl_choice_rule"], np.int8),
                    ("n_chembl_candidates", per["n_chembl_candidates"], np.int16),
                    ("n_chembl_parents", per["n_chembl_parents"], np.int16),
                    ("chembl_pref_name", per["chembl_pref_name"], None),
                    ("chembl_molecule_type", per["chembl_molecule_type"], None),
                    ("chembl_max_phase", per["chembl_max_phase"], np.float32), ("inchikey", per["inchikey"], None),
                    ("flag_ids", [""] * len(d), None)])
    cands = _frame([("drug_rank", cand["drug_rank"], np.int32), ("candidate", cand["candidate"], np.int16),
                    ("route", cand["route"], np.int8), ("name_rule", cand["name_rule"], np.int8),
                    ("field", cand["field"], np.int8), ("text", cand["text"], None),
                    ("molecule_chembl_id", cand["molecule_chembl_id"], None),
                    ("parent_chembl_id", cand["parent_chembl_id"], None), ("chosen", cand["chosen"], bool)])
    ids = sorted(mols, key=lambda m: (_num_key(m), m))
    mm = [mols[m] for m in ids]
    molecules = _frame([("chembl_id", ids, None), ("pref_name", [str(m.get("pref_name") or "") for m in mm], None),
                        ("molecule_type", [str(m.get("type") or "") for m in mm], None),
                        ("max_phase", pd.to_numeric(pd.Series([m.get("max_phase") for m in mm], dtype=object),
                                                    errors="coerce"), np.float32),
                        ("parent_chembl_id", [str(m.get("parent") or k) for k, m in zip(ids, mm)], None),
                        ("inchikey", [str(m.get("inchikey") or "") for m in mm], None),
                        ("synonyms", ["|".join(str(s) for s in m.get("synonyms") or []) for m in mm], None),
                        ("atc_codes", ["|".join(str(s) for s in m.get("atc") or []) for m in mm], None)])
    tcols = [("drug_rank", np.int32), ("record", np.int16), ("parent_chembl_id", None), ("parent_chosen", bool),
             ("mec_id", np.int64), ("moa_text", None), ("action_type", None), ("target_chembl_id", None),
             ("target_pref_name", None), ("target_type", None), ("target_organism", None), ("human", bool),
             ("accessions", None), ("target_symbols", None), ("target_cols", None), ("direct_interaction", None),
             ("binding_site", None), ("refs", None), ("n_refs", np.int16)]
    tgt = _frame([(k, tg[k], dt) for k, dt in tcols])
    fl = {k: np.asarray(per[k]) for k in ("n_chembl_parents", "n_chembl_candidates", "structure_candidate",
                                          "name_candidate", "n_structure_parents", "n_name_parents")}
    fl["disjoint"] = np.asarray(per["_disjoint"], dtype=bool)
    fl["n_variants"] = np.asarray(d["n_variants"])
    fl["n_metadata_rows"] = np.asarray(d["n_metadata_rows"])
    covered = sum(1 for c in d["pubchem_cid_first"] if c and c in by_cid)
    return drugs, cands, molecules, tgt, fl, covered


# ----------------------------------------------------------------------------- legacy units (2.6; reference--final)
_STRAND_TEXT = {1: "+", -1: "-", 0: ""}


def _chrom_from_location(loc):
    s = loc.fillna("").astype(str)
    c = s.str.extract(r"^(\d{1,2}|X|Y)(?=[pqc ]|$)", expand=False).fillna("")
    return c.mask(s.str.startswith("mitochondria"), "MT")


def _legacy_gene_units(out, genes, ens, gsets, links, proteins, gtf, pairs, tok_by_gene, min_score):
    """annotations, gene_sets, string_pairs, gene_coords and paralogues with the e1e107c columns (2.6)."""
    g = genes
    chrom = g["chrom"].where(g["chrom"] != "", _chrom_from_location(g["location"]))
    has = g["coords_matched_by"].to_numpy() >= 0
    ent = pd.to_numeric(g["entrez_id"].replace("", np.nan), errors="coerce").astype(np.float64)
    words = np.array(list(HGNC_STEP_WORDS) + ["none"], dtype=object)
    ann = pd.DataFrame({
        "col": g["col"].astype(np.int64), "symbol": g["symbol"].astype(object),
        "ensembl_id": g["ensembl_ids"].astype(object), "hgnc_id": g["hgnc_id"], "hgnc_symbol": g["hgnc_symbol"],
        "name": g["hgnc_name"], "locus_group": g["locus_group"], "locus_type": g["locus_type"],
        "location": g["location"], "chrom": chrom.astype(object),
        "start": np.where(has, g["start"], np.nan).astype(np.float64),
        "end": np.where(has, g["end"], np.nan).astype(np.float64),
        "strand": pd.Series([_STRAND_TEXT.get(int(s), "") for s in g["strand"]], dtype=object, index=g.index),
        "biotype": g["biotype"],
        "aliases": g["aliases"], "prev_symbols": g["prev_symbols"], "gene_groups": g["gene_groups"],
        "entrez_id": ent, "uniprot": g["uniprot"].where(g["uniprot"] != "", g["hgnc_uniprot"]),
        "protein_name": g["protein_name"], "function": g["function"], "ncbi_summary": g["ncbi_summary"],
        "matched_by": words[g["hgnc_matched_by"].to_numpy().astype(int)]})
    _write(ann, out, f"{RD}/annotations.parquet")
    counts = {"annotations": len(ann)}
    del ann, chrom, ent
    _trim()
    # gene sets with SET_MIN..SET_MAX tokens present, one row per (set, token)
    index, members, raw_ids = gsets
    import pyarrow as pa
    gcol = g["col"].to_numpy(np.int64)
    gsym = pa.array([str(x) for x in g["symbol"]] + [""], type=pa.string())
    seq = np.array_equal(gcol, np.arange(len(gcol)))

    def symbols(cols):
        """The symbols of tokens (an Arrow text column, no Python string per row)."""
        cols = np.asarray(cols, dtype=np.int64)
        pos = cols if seq else pd.Index(gcol).get_indexer(cols)      # seq: col = row of genes.parquet
        return _str_col(gsym.take(pa.array(np.where((pos >= 0) & (pos < len(gcol)), pos, len(gcol)))))
    gs = None
    if len(index):
        off, vals = _list_parts(members["cols"])
        sid = np.repeat(members["set_id"].to_numpy(np.int64), np.diff(off))
        base = int(max(int(vals.max()) if len(vals) else 0, 0)) + 1
        sc = np.unique(sid * base + vals.astype(np.int64))               # distinct (set, token), set then token order
        ps, pcol = sc // base, sc % base
        pos = pd.Index(index["set_id"].to_numpy(np.int64)).get_indexer(ps)
        cnt = np.bincount(pos, minlength=len(index))
        sel = (cnt[pos] >= SET_MIN) & (cnt[pos] <= SET_MAX)
        pos, pcol = pos[sel], pcol[sel]
        rid = np.asarray(list(raw_ids), dtype=object)
        gs = pd.DataFrame({"source": index["source"].astype(object).to_numpy()[pos],
                           "set": index["set_name"].astype(object).to_numpy()[pos], "col": pcol.astype(np.int64),
                           "symbol": symbols(pcol), "set_id": rid[index["set_id"].to_numpy(np.int64)[pos]],
                           "set_size": index["n_listed"].to_numpy(np.int64)[pos],
                           "n_present": cnt[pos].astype(np.int64)})
    if gs is None or not len(gs):
        gs = pd.DataFrame({"source": pd.Series([], dtype=object), "set": pd.Series([], dtype=object),
                           "col": np.zeros(0, np.int64), "symbol": pd.Series([], dtype=object),
                           "set_id": pd.Series([], dtype=object), "set_size": np.zeros(0, np.int64),
                           "n_present": np.zeros(0, np.int64)})
    _write(gs, out, f"{RD}/gene_sets.parquet")
    counts["gene_sets"] = len(gs)
    del gs
    _trim()
    # STRING pairs of placed proteins with score >= STRING_LEGACY_MIN: token pairs, the largest score
    sp = pd.DataFrame({"col_a": np.zeros(0, np.int64), "col_b": np.zeros(0, np.int64), "score": np.zeros(0, np.int32)})
    if links is not None and proteins is not None and len(links):
        poff, pvals = _list_parts(proteins["cols"])
        base = int(pvals.max()) + 1 if len(pvals) else 1            # token pair key lo * base + hi, then the score
        pa_, pb_, sco = (links[c].to_numpy() for c in ("protein_a", "protein_b", "combined_score"))
        keys = _Grow(0)
        for i in range(0, len(links), LEGACY_BLOCK_ROWS):           # links in blocks: only the keys are kept
            j = slice(i, i + LEGACY_BLOCK_ROWS)
            sel = np.flatnonzero(sco[j] >= int(min_score))
            ca, cb, rep = _cross(poff, pvals, pa_[j][sel], poff, pvals, pb_[j][sel])
            ok = np.flatnonzero(ca != cb)
            lo, hi = np.minimum(ca[ok], cb[ok]).astype(np.int64), np.maximum(ca[ok], cb[ok]).astype(np.int64)
            keys.add((lo * base + hi) << 16 | (sco[j][sel][rep[ok]].astype(np.int64) + _SC))
            del sel, ca, cb, rep, ok, lo, hi
        del pa_, pb_, sco, poff, pvals
        k = keys.array()
        del keys
        k.sort()
        last = _group_last(k, 16)                                    # the largest score of a token pair
        k = k[last]
        del last
        sp = pd.DataFrame({"col_a": ((k >> 16) // base).astype(np.int64), "col_b": ((k >> 16) % base).astype(np.int64),
                           "score": ((k & 0xFFFF) - _SC).astype(np.int32)})
        del k
    _write(sp, out, f"{RD}/string_pairs.parquet")
    counts["string_pairs"] = len(sp)
    del sp
    _trim()
    # GTF gene rows on the primary chromosomes
    if gtf is not None:
        gp = gtf[gtf["chrom"].isin(PRIMARY_CHROMS)]
        gc = pd.DataFrame({"ensembl_id": gp["gene_id"].astype(object), "symbol": gp["gene_name"].astype(object),
                           "chrom": gp["chrom"].astype(object), "start": gp["start"].astype(np.int64),
                           "end": gp["end"].astype(np.int64),
                           "strand": pd.Series([_STRAND_TEXT.get(int(s), "") for s in gp["strand"]], dtype=object,
                                               index=gp.index),
                           "biotype": gp["gene_biotype"].astype(object)}).reset_index(drop=True)
    else:
        gc = _frame([("ensembl_id", [], None), ("symbol", [], None), ("chrom", [], None), ("start", [], np.int64),
                     ("end", [], np.int64), ("strand", [], None), ("biotype", [], None)])
    _write(gc, out, f"{RD}/gene_coords.parquet")
    counts["gene_coords"] = len(gc)
    del gc
    _trim()
    if pairs is not None:       # e1e107c: the file exists only when the Compara rows were read; its presence is what
        pp = _legacy_paralogues(pairs, symbols)          # relations.read_sharing_source reads as "paralogues loaded"
        _write(pp, out, f"{RD}/paralogues.parquet")
        counts["paralogues"] = len(pp)
    return counts


def _cross(oa, va, ia, ob, vb, ib):
    """Every (token of row ia[k] of CSR a, token of row ib[k] of CSR b), k ascending, a's tokens outer: (cols a,
    cols b, k), int32 throughout."""
    sa, sb = oa[ia].astype(np.int32), ob[ib].astype(np.int32)
    na, nb = oa[ia + 1].astype(np.int32) - sa, ob[ib + 1].astype(np.int32) - sb
    m = na * nb
    rep = np.repeat(np.arange(len(m), dtype=np.int32), m)
    t = np.arange(len(rep), dtype=np.int32)
    t -= np.repeat((np.cumsum(m, dtype=np.int64) - m).astype(np.int32), m)          # position inside row k
    nbr = np.maximum(nb, 1)[rep]
    ca = va[sa[rep] + t // nbr]
    cb = vb[sb[rep] + t % nbr]
    return ca, cb, rep


def _legacy_paralogues(pairs, symbols):
    """paralogues.parquet (e1e107c columns): every token pair (col_a < col_b) of a Compara pair's tokens, the row of
    the largest identity (NaN last; then the first pair in compara_pairs order) with its other identity and types.
    The token pairs are made for LEGACY_BLOCK_ROWS Compara pairs at a time; only (key, row, identities) are kept."""
    oa, va = _list_parts(pairs["cols_a"])
    ob, vb = _list_parts(pairs["cols_b"])
    i_ab, i_ba = pairs["identity_ab"].to_numpy(np.float32), pairs["identity_ba"].to_numpy(np.float32)
    base = int(max(va.max() if len(va) else 0, vb.max() if len(vb) else 0)) + 1
    parts = []
    for i in range(0, len(pairs), LEGACY_BLOCK_ROWS):
        ix = np.arange(i, min(i + LEGACY_BLOCK_ROWS, len(pairs)))
        ca, cb, rep = _cross(oa, va, ix, ob, vb, ix)
        ok = np.flatnonzero(ca != cb)
        ca, cb, rep = ca[ok], cb[ok], rep[ok] + i
        up = ca < cb
        parts.append((np.minimum(ca, cb).astype(np.int64) * base + np.maximum(ca, cb), rep,
                      np.where(up, i_ab[rep], i_ba[rep]), np.where(up, i_ba[rep], i_ab[rep])))
        del ix, ca, cb, ok, up
    del oa, va, ob, vb
    key, rep, ia, ib = ([np.concatenate([p[j] for p in parts]) for j in range(4)] if parts else
                        [np.zeros(0, dtype=dt) for dt in (np.int64, np.int32, np.float32, np.float32)])
    del parts
    o = np.argsort(key, kind="stable")                                # token pair, then compara_pairs order
    key = key[o]
    pick = _group_first(key, ia[o])
    sel, key = o[pick], key[pick]
    del o, pick
    lo, hi = key // base, key % base
    import pyarrow as pa
    codes, texts = _text_codes(pairs["homology_types"])
    types = _str_col(pa.array(list(texts), type=pa.string()).take(pa.array(codes[rep[sel]])))
    return pd.DataFrame({"col_a": lo.astype(np.int64), "col_b": hi.astype(np.int64),
                         "symbol_a": symbols(lo), "symbol_b": symbols(hi),
                         "identity": ia[sel].astype(np.float32), "homology_identity": ib[sel].astype(np.float32),
                         "homology_type": types})


def _group_first(key, ident):
    """Per run of equal key (sorted, stable): the position of the row with the largest ident (NaN last), the first
    such row on a tie. Runs of one row are taken as they are; only the rows of longer runs are compared."""
    n = len(key)
    if not n:
        return np.zeros(0, dtype=np.int64)
    new = np.empty(n, dtype=bool)
    new[0] = True
    np.not_equal(key[1:], key[:-1], out=new[1:])
    st = np.flatnonzero(new)
    del new
    size = np.diff(np.append(st, n))
    dg = np.flatnonzero(size > 1)
    if len(dg):
        ds, dz = st[dg], size[dg]
        off = np.cumsum(dz) - dz
        r = np.repeat(ds - off, dz) + np.arange(int(dz.sum()))             # the rows of the longer runs
        v = ident[r]
        top = np.repeat(np.fmax.reduceat(v, off), dz)
        ci = np.flatnonzero((v == top) | np.isnan(top))                  # rows holding the largest (all when NaN)
        grp = np.searchsorted(off, ci, side="right") - 1
        st[dg] = r[ci[np.flatnonzero(np.append(True, grp[1:] != grp[:-1]))]]
    return st


def _text_codes(series):
    """(int64 code per row, object array of the distinct texts) of a text column, without a Python string per row."""
    import pyarrow as pa
    if isinstance(series.dtype, pd.StringDtype) and hasattr(series.array, "__arrow_array__"):
        arr = pa.chunked_array(series.array.__arrow_array__()).combine_chunks().dictionary_encode()
        return np.asarray(arr.indices, dtype=np.int64), np.asarray(arr.dictionary.to_pylist(), dtype=object)
    codes, texts = pd.factorize(series)
    return np.asarray(codes, dtype=np.int64), np.asarray(list(texts.astype(object)), dtype=object)


def _write_legacy_drug_files(out, drugs, snap, h):
    """drug_annotations, drug_mechanisms and drug_classes with the e1e107c columns: `mechanisms.assign_classes` with
    EMPTY_RULES (no suite class), then the generated-text columns set to '' (2.6, 8.5)."""
    from . import mechanisms as MECH
    try:
        A, M, K, _st = MECH.assign_classes(drugs, snap, rules=EMPTY_RULES, hgnc=h)
    except Exception as e:  # noqa: BLE001 - a snapshot the e1e107c reader cannot read: the tables without ChEMBL
        log(f"  legacy drug files: the ChEMBL snapshot could not be read by the e1e107c reader ({e}); written "
            "without it")
        A, M, K, _st = MECH.assign_classes(drugs, None, rules=EMPTY_RULES, hgnc=h)
    for c in ("annotation_status", "annotation_alert", "annotation_note"):
        A[c] = ""
    M["direction"] = ""
    M["direct_interaction"] = pd.to_numeric(M["direct_interaction"], errors="coerce").astype(np.float64)
    K = K.iloc[0:0].copy()
    K["poison"] = K["poison"].astype(bool)
    for X in (A, M, K):
        for c in X.columns:
            if isinstance(X[c].dtype, pd.StringDtype) or X[c].dtype == object:
                X[c] = X[c].astype(object).where(X[c].notna(), "").astype(str).astype(object)
    _write(A.reset_index(drop=True), out, f"{RD}/drug_annotations.parquet")
    _write(M.reset_index(drop=True), out, f"{RD}/drug_mechanisms.parquet")
    _write(K.reset_index(drop=True), out, f"{RD}/drug_classes.parquet")
    return {"drug_annotations": len(A), "drug_mechanisms": len(M), "drug_classes": len(K)}


# ----------------------------------------------------------------------------- flags (section 7.1; A3)
GENE_FLAG_INPUTS = (("gene_ensembl_ids_ge", "n_ensembl_ids", "min_ids"),
                    ("gene_ensembl_id_on_tokens_ge", "n_tokens_max", "min_tokens"),
                    ("gene_hgnc_records_ge", "n_hgnc_records", "min_records"),
                    ("gene_hgnc_record_shared_ge", "hgnc_record_n_tokens", "min_tokens"),
                    ("gene_entrez_ids_ge", "n_entrez_ids", "min_ids"),
                    ("gene_gtf_rows_for_gene_id_ge", "gtf_rows_for_gene_id", "min_rows"),
                    ("gene_symbol_on_tokens_ge", "n_tokens_same_symbol", "min_tokens"))
CORE_GENE_FLAGS = ("no_reads_in_source", "gene_pooled_cpm_lt_min")     # also listed in genes.parquet flag_ids


def flag_genes(out, ctx):
    """The gene flags of the reference registry part from the written columns of genes.parquet and
    token_ensembl_ids.parquet (ctx['genes'], ctx['n_tokens_max'])."""
    g = ctx["genes"]
    vals = {c: np.asarray(g[c]) for _f, c, _t in GENE_FLAG_INPUTS if c in g}
    vals["n_tokens_max"] = np.asarray(ctx["n_tokens_max"])
    for fid, col, th in GENE_FLAG_INPUTS:
        flags.write(out, fid, vals[col] >= flags.threshold(fid, th), {col: vals[col]})


def flag_drugs(out, ctx):
    """The drug flags of the reference registry part from drugs.parquet, drug_metadata_variants.parquet and
    chembl_candidates.parquet (ctx['drug_flags'])."""
    f = ctx["drug_flags"]
    flags.write(out, "drug_metadata_rows_differ",
                f["n_variants"] >= flags.threshold("drug_metadata_rows_differ", "min_variants"),
                {"n_variants": f["n_variants"], "n_metadata_rows": f["n_metadata_rows"]})
    flags.write(out, "drug_chembl_parents_ge",
                f["n_chembl_parents"] >= flags.threshold("drug_chembl_parents_ge", "min_parents"),
                {"n_chembl_parents": f["n_chembl_parents"], "n_chembl_candidates": f["n_chembl_candidates"]})
    flags.write(out, "drug_structure_and_name_parents_differ", f["disjoint"],
                {k: f[k] for k in ("structure_candidate", "name_candidate", "n_structure_parents",
                                   "n_name_parents")})


def write_flag_ids(out, ctx):
    """flag_ids of genes.parquet (the reference gene flags and the core gene flags whose masks exist) and of
    drugs.parquet; both files rewritten (the flag-role column is the only difference). Returns the set positions
    per reference flag id (sources.json "flags")."""
    counts = {}
    for level, key, frame, rel in (("gene", "genes", ctx["genes"], f"{RD}/genes.parquet"),
                                   ("drug", "drugs", ctx["drugs"], f"{RD}/drugs.parquet")):
        ids = [i for i in flags.ids(stage=RD) if tuple(flags.entry(i).level) == (level,)]
        if level == "gene":
            ids += list(CORE_GENE_FLAGS)
        masks = {}
        for fid in ids:
            try:
                masks[fid] = flags.read_mask(out, fid)
            except (FileNotFoundError, KeyError, LookupError) as e:
                log(f"  flags: {fid} not read ({type(e).__name__}); not listed in {key} flag_ids")
        frame["flag_ids"] = flags.ids_column(masks) if masks else np.full(len(frame), "", dtype=object)
        frame["flag_ids"] = frame["flag_ids"].astype(object)
        _write(frame, out, rel)
        counts.update({fid: int(np.asarray(m, dtype=bool).sum()) for fid, m in masks.items()
                       if fid not in CORE_GENE_FLAGS})
    return counts


# ----------------------------------------------------------------------------- the stage
SOURCE_KEYS = [s["key"] for s in SOURCES] + ["compara", "chembl"]


def _empty(rel):
    """An empty frame with the declared columns of a FileSpec."""
    from . import schema
    spec = common._spec_or_raise(rel)
    data = {}
    for c in spec.columns:
        if c.dtype in schema.NUMERIC_DTYPES and c.dtype != "bool":
            data[c.name] = pd.Series([], dtype=c.dtype)
        elif c.dtype == "bool":
            data[c.name] = pd.Series([], dtype=bool)
        else:
            data[c.name] = pd.Series([], dtype=object)
    return pd.DataFrame(data)


def _guard(key, recs, fn, *args):
    """fn(*args); a source file that cannot be read is recorded as failed (error: the exception) and the stage
    continues without it (VALIDATE-REFERENCE-145)."""
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001 - a damaged or unexpected source file must not stop the stage
        msg = f"{type(e).__name__}: {e}"
        log(f"  {key}: could not be read ({msg}); its tables are written empty")
        recs.setdefault(key, {}).update(status="failed", error=msg)
        return None


def _set_n_rows(recs, key, n, skipped=None, skipped_ids=None, reason=""):
    """n_rows (records read), rows_skipped (records of the file not written: counted), skipped_ids (their ids) and
    skipped_reason of a source record (rule A4)."""
    if key in recs:
        recs[key]["n_rows"] = None if n is None else int(n)
        recs[key]["rows_skipped"] = None if skipped is None else int(skipped)
        recs[key]["skipped_ids"] = [str(x) for x in (skipped_ids or [])]
        recs[key]["skipped_reason"] = str(reason or "") if skipped else ""


def _sidecar_counts(path, **counts):
    """Records the row counts of a cached file in its sidecar (need reads them: 2.7)."""
    side = _read_sidecar(path)
    if side and any(side.get(k) != v for k, v in counts.items()):
        try:
            write_json(dict(side, **counts), _sidecar_path(path))
        except OSError:
            pass


def run_stage(out, opts):
    """The reference stage (2.4): downloads or cached files, the tables of 2.5, the flags of 7.1, the legacy units of
    2.6, sources.json, info.json and README.md. Returns label-free counts for the stamp."""
    t0 = time.time()
    del _TEMPS_LEFT[:]
    offline = bool(getattr(opts, "offline", False))
    refresh = bool(getattr(opts, "refresh_reference", False))
    mem = float(getattr(opts, "memory_gb", None) or 4.0)
    tries, timeout = int(getattr(opts, "tries", None) or 4), float(getattr(opts, "timeout", None) or 120)
    want = getattr(opts, "sources", None)
    rd = os.path.join(out, RD)
    os.makedirs(rd, exist_ok=True)
    cache_dir = os.path.abspath(opts.reference_cache) if getattr(opts, "reference_cache", None) \
        else os.path.join(out, *common.REFERENCE_CACHE.split("/"))
    os.makedirs(cache_dir, exist_ok=True)
    g = tahoe_genes(out)
    d, var, tinfo = _drug_tables(out)
    log(f"Reference: {len(g):,} gene tokens, {len(d):,} drugs; cache {cache_dir}" + (" (offline)" if offline else ""))
    todo = [s for s in SOURCES if not want or s["key"] in want]
    need_dl = [s for s in todo + ([COMPARA] if not want or "compara" in want else [])
               if refresh or not os.path.exists(os.path.join(cache_dir, s["file"]))]
    probes = {}
    if need_dl and not offline:
        log(f"  sizes of the {len(need_dl)} file(s) to download:")
        for s in need_dl:
            probes[s["key"]] = _probe(s["url"]) if s.get("probe", True) else (None, "")
            log(f"    {s['key']:<13} {_mb(probes[s['key']][0]):>12}  {s['url'][:100]}")
    files, recs = {}, {}
    for s in todo:
        size, lm = probes.get(s["key"], (None, ""))
        files[s["key"]], recs[s["key"]] = fetch(s, cache_dir, offline=offline, refresh=refresh, tries=tries,
                                                timeout=timeout, size=size, last_modified=lm)
        log(f"  {s['key']}: {recs[s['key']]['status']}" + (f" ({recs[s['key']]['error']})"
                                                         if recs[s["key"]]["error"] else ""))
    if not want or "compara" in want:
        files["compara"], recs["compara"] = fetch_compara(cache_dir, offline=offline, refresh=refresh, tries=tries,
                                                          timeout=timeout)
    snap = None
    if not want or "chembl" in want:
        fd = pd.DataFrame({"drug": d["drug"].astype(str), "pubchem_cid": d["pubchem_cid_first"].astype(str)})
        snap, recs["chembl"] = fetch_chembl(fd, cache_dir, offline=offline, refresh=refresh, tries=tries,
                                            timeout=timeout)
        k_, n_ = _covers(snap, fd)
        recs["chembl"]["drugs_covered"] = int(k_)
        log(f"  chembl: {recs['chembl']['status']}; snapshot covers {k_} of {n_} drugs")
    # ---- read the source files
    hgnc_counts = {"records_read": 0, "approved": 0, "not_approved": 0, "group_records_skipped": 0,
                   "group_records_skipped_ids": []}
    h = None
    if files.get("hgnc"):
        res = _guard("hgnc", recs, _read_hgnc_all, files["hgnc"])
        if res is not None:
            h, n_read, n_not = res
            hgnc_counts.update(records_read=int(n_read), approved=int(len(h)), not_approved=int(n_not))
            _set_n_rows(recs, "hgnc", n_read, 0)
            _sidecar_counts(files["hgnc"], n_rows=int(n_read))
    gtf = prots = None
    if files.get("ensembl"):
        res = _guard("ensembl", recs, read_gtf, files["ensembl"], recs["ensembl"])
        if res is not None:
            gtf, prots = res
            _set_n_rows(recs, "ensembl", len(gtf), 0)
            _sidecar_counts(files["ensembl"], n_rows=int(len(gtf)))
    u = nc = None
    res = _guard("uniprot", recs, read_uniprot, files["uniprot"]) if files.get("uniprot") else None
    if res is not None:
        u, skipped = res
        _set_n_rows(recs, "uniprot", len(u), len(skipped), skipped,
                    "rows not marked reviewed (the query asks for reviewed entries)")
        _sidecar_counts(files["uniprot"], n_rows=int(len(u) + len(skipped)))
    res = _guard("ncbi", recs, read_ncbi, files["ncbi"]) if files.get("ncbi") else None
    if res is not None:
        nc, skipped = res
        _set_n_rows(recs, "ncbi", len(nc), len(skipped), skipped,
                    "a later human row of a GeneID already read (the first row's summary is used)")
        _sidecar_counts(files["ncbi"], n_rows=int(len(nc) + len(skipped)))
    gmts = []
    for key in ("hallmark", "reactome"):
        sets = _guard(key, recs, read_gmt, files[key]) if files.get(key) else None
        if sets is not None:
            _set_n_rows(recs, key, len(sets), 0)
            _sidecar_counts(files[key], n_members=int(sum(len(m) for _n, _i, m in sets)))
        gmts.append((key, sets))
    # ---- gene tables
    genes, tokids, gtf_tab, hs_tab, idx, matched, ctx = _gene_tables(g, h, gtf, prots, u, nc)
    del u, nc
    tok_by_gene = {}
    for c, es, he in zip(ctx["cols"], ctx["ens"], ctx["hg_ens"]):
        for e in list(es) + ([he] if he else []):
            tok_by_gene.setdefault(e, set()).add(c)
    _write(genes, out, f"{RD}/genes.parquet")
    _write(tokids, out, f"{RD}/token_ensembl_ids.parquet")
    _write(gtf_tab if gtf_tab is not None else _empty(f"{RD}/gtf_genes.parquet"), out, f"{RD}/gtf_genes.parquet")
    _write(hs_tab if hs_tab is not None else _empty(f"{RD}/hgnc_symbols.parquet"), out,
           f"{RD}/hgnc_symbols.parquet")
    n_max = np.zeros(len(genes), dtype=np.int16)
    if len(tokids):
        mx = tokids.groupby("col")["n_tokens_with_id"].max()
        pos = pd.Series(np.arange(len(genes)), index=genes["col"].to_numpy())
        n_max[pos.loc[mx.index].to_numpy()] = mx.to_numpy()
    n_tok, n_gtf, n_hs = len(tokids), 0 if gtf_tab is None else len(gtf_tab), 0 if hs_tab is None else len(hs_tab)
    del tokids, gtf_tab, hs_tab
    _trim()
    s_index, s_members, skipped, raw_ids = _set_tables(gmts, h, idx, ctx["rec_tokens"])
    del gmts
    hgnc_counts.update(group_records_skipped=len(skipped), group_records_skipped_ids=list(skipped))
    _write(s_index, out, f"{RD}/gene_set_index.parquet")
    _write(s_members, out, f"{RD}/gene_set_members.parquet")
    proteins = links = None
    if files.get("string_links") and files.get("string_info"):
        proteins = _guard("string_info", recs, place_string_proteins, files["string_info"], prots, tok_by_gene, idx)
        if proteins is not None:
            n_info = len(proteins)
            _set_n_rows(recs, "string_info", n_info, 0)
            bad = []
            res = _guard("string_links", recs, string_links, files["string_links"], proteins["string_protein_id"],
                         mem, bad, _read_sidecar(files["string_links"]).get("n_rows"))
            if res is not None:
                links, n_lines, extra = res
                _set_n_rows(recs, "string_links", n_lines, len(bad), bad, "lines with another number of fields")
                recs["string_links"]["proteins_not_in_info"] = len(extra)
                if extra:
                    log(f"  string_links: {len(extra):,} proteins of the links file are not in the info file; "
                        "string_proteins lists them after the info rows")
                    proteins = place_string_proteins(files["string_info"], prots, tok_by_gene, idx, extra)
                _sidecar_counts(files["string_links"], n_rows=int(n_lines), n_links=int(len(links)))
    _write(proteins if proteins is not None else _empty(f"{RD}/string_proteins.parquet"), out,
           f"{RD}/string_proteins.parquet")
    _write(links if links is not None else _empty(f"{RD}/string_links.parquet"), out, f"{RD}/string_links.parquet")
    _trim()
    pairs = None
    if files.get("compara"):
        res = _guard("compara", recs, compara_pairs, files["compara"], tok_by_gene, mem)
        if res is not None:
            pairs, n_par, n_skip, skip_ids = res
            _set_n_rows(recs, "compara", n_par, n_skip, skip_ids, "rows whose two gene ids are equal (no pair; the "
                        "gene ids listed) and lines with another number of fields")
            _sidecar_counts(files["compara"], n_rows=int(n_par), n_pairs=int(len(pairs)))
    _write(pairs if pairs is not None else _empty(f"{RD}/compara_pairs.parquet"), out, f"{RD}/compara_pairs.parquet")
    _trim()
    # ---- drug tables
    drugs, cands, mols, tgt, dfl, _cov = _drug_frames(d, snap, h, idx)
    if snap is not None and "chembl" in recs:
        _set_n_rows(recs, "chembl", len(snap.get("drugs") or []), 0)
    _write(drugs, out, f"{RD}/drugs.parquet")
    _write(var, out, f"{RD}/drug_metadata_variants.parquet")
    _write(cands, out, f"{RD}/chembl_candidates.parquet")
    _write(mols, out, f"{RD}/chembl_molecules.parquet")
    _write(tgt, out, f"{RD}/chembl_drug_targets.parquet")
    # ---- flags (after every table), then the flag_ids columns
    fctx = {"genes": genes, "drugs": drugs, "n_tokens_max": n_max, "drug_flags": dfl}
    flag_genes(out, fctx)
    flag_drugs(out, fctx)
    n_flags = write_flag_ids(out, fctx)
    log("  flags set: " + ", ".join(f"{k} {v:,}" for k, v in n_flags.items()))
    # ---- legacy units (2.6), last
    rows_legacy = _legacy_gene_units(out, genes, ctx["ens"], (s_index, s_members, raw_ids), links, proteins, gtf,
                                     pairs, tok_by_gene, getattr(opts, "min_string_score", None) or STRING_LEGACY_MIN)
    rows_legacy.update(_write_legacy_drug_files(out, tahoe_drugs(out), snap, h))
    # ---- records
    rows = {"genes": len(genes), "token_ensembl_ids": n_tok, "gtf_genes": n_gtf,
            "gene_set_index": len(s_index), "gene_set_members": len(s_members), "hgnc_symbols": n_hs,
            "string_proteins": 0 if proteins is None else len(proteins), "string_links": 0 if links is None
            else len(links), "compara_pairs": 0 if pairs is None else len(pairs), "drugs": len(drugs),
            "drug_metadata_variants": len(var), "chembl_candidates": len(cands), "chembl_molecules": len(mols),
            "chembl_drug_targets": len(tgt), **rows_legacy}
    off, vals = _list_parts(s_members["cols_matched_by"]) if len(s_members) else (np.zeros(1, np.int64), [])
    placed = np.full(len(off) - 1, -1, dtype=np.int64)
    nz = np.flatnonzero(np.diff(off) > 0)
    if len(nz):
        placed[nz] = np.minimum.reduceat(np.asarray(vals, dtype=np.int64), off[:-1][nz])   # smallest code per member
    both = []
    if pairs is not None and len(pairs):
        both = sum((np.diff(_list_parts(pairs[c])[0]) > 0).astype(np.int64) for c in ("cols_a", "cols_b"))
    matched.update(sets=_codes(placed), string=_codes(proteins["placed_by"] if proteins is not None else []),
                   compara=_codes(both))
    for k in recs:
        recs[k].setdefault("n_rows", None)
        recs[k].setdefault("rows_skipped", None)
        recs[k].setdefault("skipped_ids", [])
        recs[k].setdefault("skipped_reason", "")
    write_json({"written": _now(), "cache_dir": cache_dir, "sources": recs, "hgnc": hgnc_counts, "matched": matched,
                "tahoe_annotation": tinfo, "chembl": {"release": str((snap or {}).get("chembl_release") or "")},
                "suite_rules": suite_rules(), "summary": dict(rows), "flags": n_flags},
               os.path.join(rd, "sources.json"))
    info = {"rows": dict(rows)}
    info.update(common.stage_records(RD))
    info.update(minutes=round((time.time() - t0) / 60, 2), peak_rss_mb=common.peak_rss_mb(),
                temporaries_left=list(_TEMPS_LEFT))
    write_json(info, os.path.join(rd, "info.json"))
    from . import schema
    from . import tlib as T
    T.write_text_atomic(os.path.join(rd, "README.md"), schema.readme(RD))
    log(f"Reference done: {rows['genes']:,} tokens ({matched['hgnc']} by HGNC step), {rows['drugs']} drugs, "
        f"{rows['chembl_candidates']} ChEMBL candidates -> {rd} ({info['minutes']} min)")
    return {"genes": int(len(genes)), "drugs": int(len(drugs)),
            "sources": {k: str(v.get("status") or "") for k, v in recs.items()}}


# ----------------------------------------------------------------------------- memory and disk (2.7)
def _cached_size(cache_dir, src_file):
    """(bytes of the cached file or None, its sidecar)."""
    p = os.path.join(cache_dir, src_file)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        return os.path.getsize(p), _read_sidecar(p)
    return None, {}


def _count(size_side, name, plan):
    """(count, 'cache') from the sidecar of a cached file when it records the count and the file's size, else
    (plan, 'plan')."""
    size, side = size_side
    v = side.get(name)
    if size is not None and v is not None and side.get("bytes") is not None and int(side["bytes"]) == size:
        return int(v), "cache"
    return int(plan), "plan"


def need_phases(dims, opts):
    """(holds of each phase of the stage in GB, the counts they use, where each count came from) (2.7). The phases
    and what is alive in each (delivery section 7): 'gene_tables' (the source tables and the gene-table work per
    gene), 'string' (genes, gene sets, every links line as an int64 key and the read block), 'compara' (genes, gene
    sets, the links frame, every Compara row as codes and the read block) and 'legacy' (genes, gene sets, links and
    Compara pairs frames, the larger of the paralogues and string_pairs work). Offline, a file not cached is not
    read: its counts are 0."""
    G = int(dims.G)
    offline = bool(getattr(opts, "offline", False))
    cache_dir = common.cache_folder(opts)
    files = {s["key"]: s["file"] for s in SOURCES}
    files.update(compara=COMPARA["file"], chembl=CHEMBL_FILE)
    sizes = {k: _cached_size(cache_dir, f) for k, f in files.items()}
    refresh = bool(getattr(opts, "refresh_reference", False))

    def read(k):                       # the file is read by the run (cached, or downloaded when online)
        return sizes[k][0] is not None or not offline

    def count(k, name, plan):
        if not read(k):
            return 0, "not read"
        return _count((None, {}) if refresh else sizes[k], name, plan)
    n, src = {}, {}
    for key, k, name, plan in (("hgnc", "hgnc", "n_rows", NEED_PLAN["hgnc"]),
                               ("gtf", "ensembl", "n_rows", NEED_PLAN["ensembl"]),
                               ("uniprot", "uniprot", "n_rows", NEED_PLAN["uniprot"]),
                               ("ncbi", "ncbi", "n_rows", NEED_PLAN["ncbi"]),
                               ("hallmark", "hallmark", "n_members", NEED_PLAN["hallmark"]),
                               ("reactome", "reactome", "n_members", NEED_PLAN["reactome"]),
                               ("lines", "string_links", "n_rows", 2 * NEED_PLAN["string_links"]),
                               ("links", "string_links", "n_links", NEED_PLAN["string_links"]),
                               ("rows", "compara", "n_rows", 2 * NEED_PLAN["compara"])):
        n[key], src[key] = count(k, name, plan)
    if not (read("string_info") and read("string_links")):
        n["lines"] = n["links"] = 0
        src["lines"] = src["links"] = "not read"
    elif src["links"] == "plan" and src["lines"] == "cache":
        n["links"], src["links"] = n["lines"] // 2, "cache"       # a link is two lines at most: one per direction
    n["proteins"], src["proteins"] = (NEED_PLAN["string_info"], "plan") if n["links"] else (0, "not read")
    n["pairs"], src["pairs"] = count("compara", "n_pairs", NEED_PLAN["compara"])
    if src["pairs"] == "plan" and src["rows"] == "cache":
        n["pairs"], src["pairs"] = n["rows"] // 2, "cache"
    n["members"], src["members"] = n["hallmark"] + n["reactome"] + n["hgnc"], "sum"   # GMT members, HGNC groups
    mem = float(getattr(opts, "memory_gb", None) or 4.0)
    B = MEM_BYTES

    def gb(x):
        return float(x) / 1e9
    src_holds = {"libraries": gb(B["libraries"]), "hgnc": gb(n["hgnc"] * B["hgnc_record"]),
                 "gtf": gb(n["gtf"] * B["gtf_row"])}
    base = dict(src_holds, genes=gb(G * B["gene"]), gene_sets=gb(n["members"] * B["set_member"]))
    s_block = common.chunk_size(mem, STRING_ROW_HOLD, STRING_BLOCK_ROWS, share=0.1, floor=1000) if n["lines"] else 0
    c_block = common.chunk_size(mem, COMPARA_ROW_HOLD, COMPARA_READ_ROWS, share=0.1, floor=1000) if n["rows"] else 0
    links = gb(n["links"] * B["string_link"])
    phases = {
        "gene_tables": dict(src_holds, uniprot=gb(n["uniprot"] * B["uniprot_entry"]),
                            ncbi=gb(n["ncbi"] * B["ncbi_row"]), gene_tables=gb(G * B["gene_peak"])),
        "string": dict(base, string_lines=gb(n["lines"] * B["string_line"]),
                       string_block=gb(s_block * STRING_ROW_HOLD)),
        "compara": dict(base, string_links=links, compara_rows=gb(n["rows"] * B["compara_row"]),
                        compara_block=gb(c_block * COMPARA_ROW_HOLD)),
        "legacy": dict(base, string_links=links, compara_pairs=gb(n["pairs"] * B["compara_pair"]),
                       legacy_units=gb(max(n["pairs"] * B["paralogue_pair"], n["links"] * B["legacy_link"])))}
    return phases, n, src


def need(dims, opts):
    """Memory, output and download sizes of the stage at dims (2.7). Memory: the holds of the phase with the largest
    sum (need_phases); the counts come from the cache sidecars (written after each read) when present, else from
    NEED_PLAN. Output bytes: OUT_BYTES per unit (a disk_bound where the size depends on the data). Downloads count
    only for files not cached; offline, a file not cached is not read, so its holds and rows are 0."""
    G, DR = int(dims.G), int(dims.DR)
    offline = bool(getattr(opts, "offline", False))
    cache_dir = common.cache_folder(opts)
    files = {s["key"]: s["file"] for s in SOURCES}
    files.update(compara=COMPARA["file"], chembl=CHEMBL_FILE)
    sizes = {k: _cached_size(cache_dir, f) for k, f in files.items()}
    phases, n, src = need_phases(dims, opts)
    peak = max(phases, key=lambda k: sum(phases[k].values()))
    units = dict(n, G=G, DR=DR)
    disk, bound = {}, {}
    for f, (unit, per, most) in OUT_BYTES.items():
        disk[f"{RD}/{f}.parquet"] = max(EMPTY_PARQUET_BYTES, int(round(units[unit] * per)))
        if most is not None:
            bound[f"{RD}/{f}.parquet"] = max(EMPTY_PARQUET_BYTES, int(round(units[unit] * most)))
    disk.update({f"{RD}/gene_set_index.parquet": 200_000, f"{RD}/chembl_molecules.parquet": 100_000,
                 f"{RD}/drug_annotations.parquet": 200_000, f"{RD}/drug_mechanisms.parquet": 200_000,
                 f"{RD}/drug_classes.parquet": 5_000, f"{RD}/sources.json": 20_000, f"{RD}/info.json": 30_000,
                 f"{RD}/README.md": 60_000})
    from . import tlib as T
    flag_files = T.flag_disk_bytes(RD, dims)
    disk.update(flag_files)
    # tlib sizes a flag record file (each one that is not a mask .npy) at one row per position; it holds the set
    # positions only: an upper bound
    bound.update({k: v for k, v in flag_files.items() if not k.endswith(".npy")})
    largest = 0
    for k, f in files.items():
        if sizes[k][0] is not None and not getattr(opts, "refresh_reference", False):
            continue
        if offline:
            continue
        b = int(sizes[k][1].get("bytes") or DOWNLOAD_BYTES_PLAN.get(k, 0))
        disk[f"cache:{f}"] = b
        largest = max(largest, b)
    tmp = {}
    if largest:
        big = max((f for k, f in files.items() if f"cache:{f}" in disk), key=lambda f: disk[f"cache:{f}"])
        tmp[f"tmp:{cache_dir.replace(os.sep, '/')}/{big}.part"] = largest
    notes = ["downloads counted only when not cached; row counts from the cache sidecars when present, else NEED_PLAN",
             "phases (GB, with the interpreter): " + ", ".join(
                 f"{k} {common.INTERPRETER_GB + sum(v.values()):.3f}" for k, v in phases.items()) + f"; peak {peak}",
             "counts: " + ", ".join(f"{k} {n[k]:,} ({src[k]})" for k in sorted(n))]
    return common.Need(RD, phases[peak], disk, tmp, notes, bound)


# ----------------------------------------------------------------------------- the `sources` command (2.8)
EXPRESSION_INCLUDE = "data/*.parquet"
TAHOE_DE_INCLUDE = "metadata/pseudobulk_differential_expression/*"


def _source_tables():
    from .stream import META
    return ([{"include": EXPRESSION_INCLUDE, "status": "read", "what": "expression files (build)"}]
            + [{"include": f"metadata/{t}.parquet", "status": "read", "what": "metadata table (build, reference)"}
               for t in META]
            + [{"include": TAHOE_DE_INCLUDE, "status": "optional", "what": "Tahoe's pseudobulk DE table, read only "
                "with --with-tahoe-de (xref)"}])


SOURCE_TABLES = _source_tables()


def _include_bytes(data, pattern):
    import glob
    if not data:
        return None
    hits = [p for p in glob.glob(os.path.join(data, *pattern.split("/")), recursive=False) if os.path.isfile(p)]
    if not hits and pattern.endswith("/*"):
        hits = [os.path.join(dp, f) for dp, _d, fs in os.walk(os.path.join(data, *pattern[:-2].split("/")))
                for f in fs]
    return sum(os.path.getsize(p) for p in hits) if hits else None


def sources_main(argv=None):
    """`python -m tahoemap sources [--list]`: the Tahoe source files (read, optional). --list prints one include
    pattern per line and nothing else (the launcher's download includes)."""
    if isinstance(argv, argparse.Namespace):
        a = argv
    else:
        ap = argparse.ArgumentParser(prog="tahoemap sources")
        ap.add_argument("--list", dest="list_sources", action="store_true")
        ap.add_argument("--data", default=None)
        a = ap.parse_args(argv)
    if getattr(a, "list_sources", False):
        for t in SOURCE_TABLES:
            print(t["include"])
        return 0
    data = getattr(a, "data", None)
    print(f"{'include':<52} {'status':<9} {'bytes':>16}  what")
    total = 0
    for t in SOURCE_TABLES:
        b = _include_bytes(data, t["include"])
        total += b or 0
        print(f"{t['include']:<52} {t['status']:<9} {('-' if b is None else f'{b:,}'):>16}  {t['what']}")
    if data:
        print(f"{'present in ' + data:<62} {total:>16,}")
    try:
        plan = common.disk_need(list(common.STAGES), common.REAL_DIMS, a)
        print(f"output disk plan of the stages at the full screen (common.disk_need): peak "
              f"{plan['peak_bytes'] / 1e9:.1f} GB (bound {plan['peak_bound_bytes'] / 1e9:.1f} GB), reference cache "
              f"{plan['cache_bytes'] / 1e9:.2f} GB; legacy stages not counted: {', '.join(plan['legacy']) or 'none'}")
    except Exception as e:  # noqa: BLE001 - the listing stands without the plan
        print(f"output disk plan not available ({type(e).__name__}: {e})")
    return 0


# ----------------------------------------------------------------------------- the e1e107c entry point
def run(out, offline=False, cache_dir=None, refresh=False, sources=None, min_string_score=400, tries=4,
        timeout=120):
    """The e1e107c signature (legacy callers): run_stage with a Namespace built from the arguments.
    min_string_score is the cut of the legacy unit string_pairs.parquet only (default STRING_LEGACY_MIN)."""
    ns = argparse.Namespace(out=out, offline=bool(offline), reference_cache=cache_dir, refresh_reference=bool(refresh),
                            sources=sources, tries=tries, timeout=timeout, memory_gb=None,
                            min_string_score=int(min_string_score))
    return run_stage(out, ns)
