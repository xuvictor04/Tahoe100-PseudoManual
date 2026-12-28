"""Schema part of the surfaces-base package (contract 6.1; 70-surfaces 12.1). The numeric dossier (`tahoe dossier`)
writes nothing under OUT, so the part declares no FileSpec; it declares the `--json` option shared by `dossier` and
the look-ups (S6), the display parameters of the dossier lists (S3: rows shown before the k-of-N line) and the
cross-reference files the dossier reads through `xref_registry.read` (R1)."""
from tahoemap.schema import Option, Param
from tahoemap.xref_registry import XrefUse

PACKAGE = "surfaces-base"

LOOKUP_COMMANDS = ("gene", "drug", "line", "pair", "module", "similar", "signature")

OPTIONS = [
    Option(flags=("--json",), dest="json",
           kwargs={"action": "store_true",
                   "help": "dossier and look-ups: print the sections as JSON (numbers as stored; NaN as null, "
                           "infinities as the strings 'inf' and '-inf')"},
           result=(), recorded=(), package=PACKAGE, commands=("dossier",) + LOOKUP_COMMANDS),
]

# rows shown per list before the k-of-N line: (list, dossier default, summary default) (70-surfaces 1.1)
_LISTS = ("drugs", "single", "lines", "partners", "members", "top_genes", "modules", "deplete", "sensitivity",
          "near_dd", "baseline_hi", "baseline_lo", "responses", "components", "records", "comparisons", "xref",
          "units", "organs", "arm_lists")

PARAMS = [Param(name=f"{kind}_n_{lst}", stage="", module="tahoemap.surfaces", attr=f"{kind.upper()}_N_{lst.upper()}",
                definition=f"rows of the {lst} list shown by the {kind} before its k-of-N line",
                unit="rows", package=PACKAGE, kind="display")
          for kind in ("dossier", "summary") for lst in _LISTS]
PARAMS.append(Param(name="console_cell_max", stage="", module="tahoemap.surfaces", attr="CELL_MAX",
                    definition="console text without --wide (surfaces.to_console): characters of a text cell shown "
                               "before the cut", unit="characters", package=PACKAGE, kind="display"))

XREF_USES = [
    XrefUse(consumer="tahoemap.surfaces",
            reads=("reference/genes.parquet", "reference/annotations.parquet", "reference/drugs*.parquet",
                   "reference/drug_annotations.parquet", "xref/crossref/*.parquet", "xref/effects/genes.parquet",
                   "xref/effects/cc_share.npy", "xref/genotype/*.parquet", "xref/genotype/response/*"),
            columns=("*",)),
]
