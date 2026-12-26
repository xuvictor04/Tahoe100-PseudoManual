"""Surface part of package reference (50-reference-xref 8.7; contract 6.2): dossier section X1 of 70-surfaces 2.2.

X1 "Cross-reference: identity" is the row of reference/genes.parquet whose col is the token's key, read through
xref_registry, with the columns of X1 in FileSpec order: HGNC approved symbol, HGNC name, location, alias and previous
symbols, the HGNC matching step as stored (hgnc_matched_by), the shortened UniProt function text and the length of the
whole text (function_chars, so a reader that shortens states "k of N characters"). The flag ids of the row are the
section's flag ids. No value is changed or chosen here."""

from tahoemap import schema, surfaces, xref_registry

CONTRACT = "2.0.0"

REL = "reference/genes.parquet"
CONSUMER = "tahoemap.surface_parts.reference"
TITLE = "Cross-reference: identity"
X1_COLUMNS = ("hgnc_symbol", "hgnc_name", "location", "aliases", "prev_symbols", "hgnc_matched_by", "function",
              "function_chars")


def x1_columns():
    """The X1 columns in the FileSpec order of reference/genes.parquet."""
    order = [c.name for c in schema.spec(REL).columns]
    return [c for c in order if c in X1_COLUMNS]


def section_x1(out: str, key: int, opts: dict | None = None) -> surfaces.Section:
    """X1 of token `key` (col): its row of reference/genes.parquet (one row; none when the key is not in the file)."""
    cols = x1_columns()
    t = xref_registry.read(out, REL, CONSUMER, columns=["col"] + cols + ["flag_ids"])
    m = (t["col"].astype("int64") == int(key)).to_numpy()
    sub = t.loc[m].reset_index(drop=True)
    ids = frozenset(i for v in sub["flag_ids"].fillna("").astype(str) for i in v.split(";") if i)
    rows = sub[cols].reset_index(drop=True)
    return surfaces.Section(title=TITLE, rows=rows, k=len(rows), n_total=len(rows), path=REL, flag_ids=ids,
                            xref=True, sid="X1", source="converted")


SECTIONS = {"X1": section_x1}
