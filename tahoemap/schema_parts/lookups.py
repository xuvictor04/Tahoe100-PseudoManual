"""Schema part of package lookups (contract 6.1; 70-surfaces 5.1, 12.1). The look-ups (tahoemap/query.py) write
nothing under OUT, so the part declares no FileSpec; it declares the look-up options `--wide` and `--single-lines`
(`--json` is the option record of surfaces-base, shared by the dossier and the look-ups), the display and method
constants the look-ups print (read with schema.param) and the cross-reference files `pair` and `drug` read through
xref_registry.read (R1). Its existence marks the package landed."""
from tahoemap.schema import Option, Param
from tahoemap.xref_registry import XrefUse

PACKAGE = "lookups"

LOOKUP_COMMANDS = ("gene", "drug", "line", "pair", "module", "similar", "signature")

OPTIONS = [
    Option(flags=("--wide",), dest="wide",
           kwargs={"action": "store_true",
                   "help": "look-ups: every column and every character (no column left out for the terminal "
                           "width, no text cut); the default when the output is not a terminal"},
           result=(), recorded=(), package=PACKAGE, commands=LOOKUP_COMMANDS),
    Option(flags=("--single-lines",), dest="single_lines",
           kwargs={"action": "store_true",
                   "help": "gene: also the single (drug-dose, line) cells of tables/drug_line_top.parquet by "
                           "stored rank, first --top rows"},
           result=(), recorded=(), package=PACKAGE, commands=("gene",)),
]


def _p(name, attr, definition, unit, kind="display"):
    return Param(name=name, stage="", module="tahoemap.query", attr=attr, definition=definition, unit=unit,
                 package=PACKAGE, kind=kind)


PARAMS = [
    _p("top_default", "TOP_DEFAULT", "rows of every look-up list before its k-of-N line unless --top is given",
       "rows"),
    _p("n_similar", "N_SIMILAR", "similar: rows of the P6 list before its k-of-N line unless --top is given", "rows"),
    _p("sig_null", "SIG_NULL", "signature: random set pairs of the null, each the sizes of the query sets", "sets",
       "method"),
    _p("sig_clip", "SIG_CLIP", "signature: each z is clipped at plus and minus this value before the means", "z",
       "method"),
    _p("sig_show", "SIG_SHOW", "signature: rows of each list before its k-of-N line unless --top is given", "rows"),
    _p("sig_p", "SIG_P", "signature: the rows with p at or below this value are counted under each list", "p"),
    _p("sig_lines_top", "SIG_LINES_TOP", "signature --lines: drug-doses shown per line and sign unless --top is "
       "given", "rows"),
    _p("pair_min_n", "PAIR_MIN_N", "pair: a Pearson r needs at least this many drug-doses with both values "
       "(else NaN)", "drug-doses", "method"),
    _p("specific_min_cpm", "SPECIFIC_MIN_CPM", "line: tokens with pooled_cpm below this value are counted under "
       "the L2 list (a count, not a cut)", "CPM"),
    _p("module0_shown", "MODULE0_SHOWN", "module 0: members shown before the k-of-N line unless --top is given",
       "rows"),
    _p("unknown_shown", "UNKNOWN_SHOWN", "a name that gives no line: lines listed before the k-of-N line unless "
       "--top is given", "rows"),
    _p("cell_max", "CELL_MAX", "terminal without --wide: characters of a text cell shown before the cut", "characters"),
]

XREF_USES = [
    XrefUse(consumer="tahoemap.query", reads=("xref/crossref/gene_pairs.parquet", "xref/crossref/drugs.parquet"),
            columns=("*",)),
]
