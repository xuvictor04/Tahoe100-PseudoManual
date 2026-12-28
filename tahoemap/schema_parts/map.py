"""Schema part of package map (contract 6.1; 70-surfaces 4, 12.1): the files of stage map, the inner spec sets of the
page data (map_data: the data object inline in the page or in the part files; map_xref: gene_map_data/xref.js), the
display parameters of the page and the cross-reference files it reads through xref_registry. Its existence marks the
package landed.

The page shell (CSS and script) is the same text in every run: compared exactly after its data block is decoded. The
data object's keys are decoded into one table or JSON file each and compared unit by unit by the roles below. Flag ids
in the data are codes into the key flag_list (role flag); flags computed from cross-references are in xref.js, declared
with package xref (the package that owns those flag sources), so the comparison treats them as that package's xref
flags."""
from tahoemap.schema import Col, FileSpec, PairRule, Param
from tahoemap.xref_registry import XrefUse

PACKAGE = "map"
M = "map"
DATA = "map_data"
XREF = "map_xref"

FLAG_MARKS = (r'<[^>]*class="[^"]*tm-flag[^"]*"[^>]*>.*?</',)
XREF_MARKS = (r'<[^>]*class="[^"]*tm-xref[^"]*"[^>]*>.*?</',)
OPTION_MARKS = (r"(?m)^Vehicle: .*$", r'<[^>]*class="[^"]*tm-option[^"]*"[^>]*>.*?</')

FILESPECS = [
    FileSpec(path=f"{M}/gene_map.html", stage="map", package=PACKAGE, kind="html", inner=DATA, text_rule="exact",
             definition="the gene map page: CSS and script (the same text in every run), the data object in "
                        "<script id=\"tm-data\"> when it is at most map_inline_max_mb MiB, else script tags of the "
                        "part files; a script tag of gene_map_data/xref.js",
             columns=(Col("*", "string", "text", "page shell: CSS, script, the inline data block"),),
             flag_text_marks=FLAG_MARKS, xref_text_marks=XREF_MARKS, option_text_marks=OPTION_MARKS),
    FileSpec(path=f"{M}/gene_map_data/part_*.js", stage="map", package=PACKAGE, kind="js", inner=DATA,
             text_rule="exact", required=False,
             definition="a part of the data object, written when the data exceed map_inline_max_mb MiB: "
                        "TAHOE_MAP_PART(<NN>, <object>); at most map_part_max_mb MiB; the per-token tables split by "
                        "col ranges (gene_map_data/index.json)",
             columns=(Col("*", "string", "text", "one call holding part of the data object"),)),
    FileSpec(path=f"{M}/gene_map_data/xref.js", stage="map", package=PACKAGE, kind="js", inner=XREF,
             text_rule="exact",
             definition="the cross-reference values the page shows after the numbers: TAHOE_MAP_XREF(<object>)",
             columns=(Col("*", "json", "xref", "one call holding the cross-reference object"),)),
    FileSpec(path=f"{M}/gene_map_data/index.json", stage="map", package=PACKAGE, kind="json",
             definition="the files of the page: inline or parts, each part with its keys, col range, bytes and "
                        "sha256; xref.js and the page with their bytes and sha256",
             columns=(Col("format", "int64", "statistic", "format number of this file (1)"),
                      Col("inline", "bool", "run_fact", "the data object is inline in the page (depends on the "
                          "bytes of the data, which follow label lengths)"),
                      Col("parts", "json", "run_fact", "one record per part file: part, file, bytes, sha256, keys, "
                          "col_lo, col_hi (a layout by bytes)", nullable=True),
                      Col("parts.*.*", "json", "run_fact", "a field of a part record", nullable=True),
                      Col("xref.file", "string", "text", "path of xref.js under map/"),
                      Col("xref.bytes", "int64", "run_fact", "digest of a file compared unit by unit elsewhere: its "
                          "size", unit="bytes"),
                      Col("xref.sha256", "string", "run_fact", "digest of a file compared unit by unit elsewhere: its "
                          "sha256"),
                      Col("page.file", "string", "text", "path of the page under map/"),
                      Col("page.bytes", "int64", "run_fact", "digest of a file compared unit by unit elsewhere: its "
                          "size", unit="bytes"),
                      Col("page.sha256", "string", "run_fact", "digest of a file compared unit by unit elsewhere: "
                          "its sha256"))),
]


def _t(path, definition, cols, keys=(), tie_group="", pairs=(), package=PACKAGE, row_rule=""):
    return FileSpec(path=path, stage="map", package=package, kind="parquet", definition=definition,
                    columns=tuple(cols), keys=tuple(keys), tie_group=tie_group, pairs=tuple(pairs), row_rule=row_rule)


def _j(path, definition, cols, package=PACKAGE):
    return FileSpec(path=path, stage="map", package=package, kind="json", definition=definition, columns=tuple(cols))


def C(name, dtype, role, definition, **kw):
    return Col(name, dtype, role, definition, **kw)


_FL = C("flags", "list<int64>", "flag", "codes into flag_list of the registry ids set at the row's keys")
_F3 = "3 significant digits of the stored float32"
_NULL = "null when the source row or value is absent"

GENES = _t("genes.parquet", "one row per token col 0..G-1 (col order): labels, graph node, tables and embed values, "
           "counts over every drug-dose", [
               C("col", "int64", "key", "token index", entity="gene"),
               C("label", "string", "label", "tables/genes label: symbol; 'symbol (ensembl_id)' where the symbol is "
                 "shared by several tokens", entity="gene", label_field="*"),
               C("symbol", "string", "label", "keys/genes symbol", entity="gene", label_field="symbol", key_list=";",
                 multiset=True),
               C("token_id", "int64", "label", "keys/genes token_id", entity="gene", label_field="token_id"),
               C("reads_total", "int64", "statistic", "keys/genes reads_total"),
               C("gene_key_tie_group", "int64", "tie", "keys/genes gene_key_tie_group (tokens with identical data)"),
               *[C(c, "float64", "statistic", f"graph/nodes {c} ({_F3}; null when NaN: not drawn)", nullable=True)
                 for c in ("x", "y", "xs", "ys", "xm", "ym", "xsm", "ysm")],
               C("module", "int64", "statistic", "graph/nodes module (0: none)"),
               C("side_code", "int64", "statistic", "graph/nodes side_code"),
               C("arm_code", "int64", "statistic", "graph/nodes arm_code"),
               C("axis_proj", "float64", "statistic", f"graph/nodes axis_proj ({_F3})", nullable=True),
               C("member_order", "int64", "order", "graph/nodes member_order (0 outside modules)"),
               C("degree", "int64", "statistic", "graph/nodes degree"),
               C("pooled_cpm", "float64", "statistic", f"tables/genes pooled_cpm ({_F3})", nullable=True),
               C("n_dd_with_value", "int64", "statistic", f"tables/genes n_dd_with_value ({_NULL})", nullable=True),
               C("n_dd_up", "int64", "statistic", f"tables/genes n_dd_up: drug-doses with call +1 ({_NULL})",
                 nullable=True),
               C("n_dd_down", "int64", "statistic", f"tables/genes n_dd_down: drug-doses with call -1 ({_NULL})",
                 nullable=True),
               C("n_dd_up_unscaled", "int64", "twin", f"drug-doses with call_unscaled +1 ({_NULL})", twin_of="n_dd_up",
                 nullable=True),
               C("n_dd_down_unscaled", "int64", "twin", f"drug-doses with call_unscaled -1 ({_NULL})",
                 twin_of="n_dd_down", nullable=True),
               C("n_dd_z_pos", "int64", "statistic", "gene_dd rows of the token with z > 0"),
               C("n_dd_z_neg", "int64", "statistic", "gene_dd rows of the token with z < 0"),
               C("n_dd_z_zero", "int64", "statistic", "gene_dd rows of the token with z == 0"),
               C("n_dd_z_nan", "int64", "statistic", "gene_dd rows of the token with z NaN"),
               C("up_tied_beyond", "int64", "tie", "drugs rows with z > 0 beyond the first map_n_drugs whose z "
                 "equals that of the last shown row"),
               C("down_tied_beyond", "int64", "tie", "the same for z < 0"),
               C("lines_n", "int64", "statistic", "line_effects rows of the token (N of the lines list)"),
               C("lines_nan", "int64", "statistic", "line_effects rows of the token with a NaN order value "
                 "(n_dd_up + n_dd_down or response_sd; sorted last, counted in the k of N line)"),
               C("lines_tied_beyond", "int64", "tie", "lines beyond the first map_n_lines equal on both order "
                 "values to the last shown row"),
               C("partners_n", "int64", "statistic", "relations of_n of the token (N of the partners list; 0 without "
                 "relations rows)"),
               C("n_lines_expressing", "int64", "flag_tally", f"tables/genes n_lines_expressing (a flag tally; "
                 f"{_NULL})", nullable=True),
               C("in_fit", "bool", "statistic", "embed/genes in_fit (false without an embed row)"),
               C("n_responsive_contexts", "int64", "statistic", "embed/genes n_responsive_contexts (null without an "
                 "embed row)", nullable=True),
               C("why", "int64", "statistic", "n_responsive_contexts (null when NaN), or -3: no row in "
                 "embed/genes.parquet", nullable=True),
               _FL], keys=("col",), tie_group="gene_key_tie_group")

PARTNERS = _t("partners.parquet", "per token the first map_n_partners relations rows by relations rank (col order, "
              "then rank, then col_b)", [
                  C("col", "int64", "key_ref", "the token (relations col_a)", entity="gene"),
                  C("col_b", "int64", "key_ref", "the partner token", entity="gene"),
                  C("rank", "int64", "order", "relations rank"),
                  C("rank_tie_group", "int64", "tie", "relations rank_tie_group"),
                  *[C(c, "float64", "statistic", f"relations {c} ({_F3})", nullable=True)
                    for c in ("cos", "z_gene", "cos_half1", "cos_half2")],
                  C("same_sign_halves", "bool", "statistic", "relations same_sign_halves"),
                  C("fdr", "float64", "statistic", "relations fdr (2 significant digits)", nullable=True),
                  C("half_rule_code", "int64", "statistic", "relations half_rule_code (0, 1, 2)"),
                  _FL], keys=("col", "col_b"), tie_group="rank_tie_group")

DRUGS = _t("drugs.parquet", "per token the first map_n_drugs gene_dd rows with z > 0 by z descending, then dd "
           "(sign 1), and with z < 0 by z ascending, then dd (sign -1)", [
               C("col", "int64", "key_ref", "the token", entity="gene"),
               C("sign", "int64", "statistic", "1: the z > 0 list, -1: the z < 0 list"),
               C("pos", "int64", "order", "position in the list (1-based)"),
               C("rank", "int64", "order", "competition rank of z in the list (rows equal on z share a rank)"),
               C("dd", "int64", "key_ref", "the drug-dose", entity="dd"),
               C("lfc", "float64", "value", f"gene_dd lfc ({_F3})", nullable=True),
               C("lfc_W0", "float64", "twin", f"gene_dd lfc_W0 ({_F3})", nullable=True, twin_of="lfc"),
               C("z", "float64", "value", f"gene_dd z ({_F3})", nullable=True),
               C("z_unscaled", "float64", "twin", f"gene_dd z_unscaled ({_F3})", nullable=True, twin_of="z"),
               C("log10_q", "float64", "statistic", "gene_dd log10_q_up (sign 1) or log10_q_down (sign -1)",
                 nullable=True),
               C("log10_q_unscaled", "float64", "twin", "the unscaled twin of log10_q", nullable=True,
                 twin_of="log10_q"),
               C("call", "int64", "statistic", "gene_dd call"),
               C("call_unscaled", "int64", "twin", "gene_dd call_unscaled", twin_of="call"),
               C("n_lines", "int64", "statistic", "gene_dd n_lines_up (sign 1) or n_lines_down (sign -1)"),
               C("n_lines_unscaled", "int64", "twin", "the unscaled twin of n_lines", twin_of="n_lines"),
               C("n_lines_with_value", "int64", "statistic", "gene_dd n_lines_with_value"),
               C("lfc_vs_dmso", "float64", "value", f"gene_dd lfc_vs_dmso ({_F3})", nullable=True),
               C("lfc_vs_dmso_W0", "float64", "twin", f"gene_dd lfc_vs_dmso_W0 ({_F3})", nullable=True,
                 twin_of="lfc_vs_dmso"),
               C("n_wells", "int64", "design", "gene_dd n_wells"),
               _FL], keys=("col", "sign", "dd"))

LINES = _t("lines.parquet", "per token the first map_n_lines line_effects rows by (n_dd_up + n_dd_down) descending, "
           "response_sd descending, line", [
               C("col", "int64", "key_ref", "the token", entity="gene"),
               C("pos", "int64", "order", "position in the list (1-based)"),
               C("rank", "int64", "order", "competition rank on the two order values (each compared on its own)"),
               C("line", "int64", "key_ref", "the line", entity="line"),
               C("n_dd_up", "int64", "statistic", f"line_effects n_dd_up ({_NULL})", nullable=True),
               C("n_dd_down", "int64", "statistic", f"line_effects n_dd_down ({_NULL})", nullable=True),
               C("n_dd_up_unscaled", "int64", "twin", f"line_effects n_dd_up_unscaled ({_NULL})", twin_of="n_dd_up",
                 nullable=True),
               C("n_dd_down_unscaled", "int64", "twin", f"line_effects n_dd_down_unscaled ({_NULL})",
                 twin_of="n_dd_down", nullable=True),
               C("response_sd", "float64", "statistic", f"line_effects response_sd ({_F3})", nullable=True),
               C("response_sd_W0", "float64", "twin", f"line_effects response_sd_W0 ({_F3})", nullable=True,
                 twin_of="response_sd"),
               C("baseline_cpm", "float64", "statistic", f"line_effects baseline_cpm ({_F3})", nullable=True),
               *[x for s in ("up", "down") for x in (
                   C(f"best_{s}_dd", "int64", "key_ref", f"line_effects best_{s}_dd (-1: none as stored; {_NULL})",
                     entity="dd", nullable=True),
                   C(f"best_{s}_n_tied", "int64", "tie", f"line_effects best_{s}_n_tied ({_NULL})", nullable=True),
                   C(f"best_{s}_lfc", "float64", "value", f"line_effects best_{s}_lfc ({_F3})", nullable=True),
                   C(f"best_{s}_lfc_W0", "float64", "twin", f"line_effects best_{s}_lfc_W0", nullable=True,
                     twin_of=f"best_{s}_lfc"),
                   C(f"best_{s}_z", "float64", "value", f"line_effects best_{s}_z ({_F3})", nullable=True),
                   C(f"best_{s}_z_unscaled", "float64", "twin", f"line_effects best_{s}_z_unscaled", nullable=True,
                     twin_of=f"best_{s}_z"),
                   C(f"best_{s}_unscaled_dd", "int64", "key_ref", f"line_effects best_{s}_unscaled_dd: the twin of "
                     f"best_{s}_dd chosen on the unscaled per-line z (-1: none as stored; {_NULL})", entity="dd",
                     nullable=True),
                   C(f"best_{s}_unscaled_n_tied", "int64", "tie", f"line_effects best_{s}_unscaled_n_tied ({_NULL})",
                     nullable=True),
                   C(f"best_{s}_unscaled_z", "float64", "twin", f"line_effects best_{s}_unscaled_z: the unscaled "
                     f"per-line z at best_{s}_unscaled_dd ({_F3})", nullable=True, twin_of=f"best_{s}_z"))],
               C("expressed", "bool", "flag", "line_effects expressed (none of the line CPM flags set)"),
               _FL], keys=("col", "line"))

MODULES = _t("modules.parquet", "one row per module of graph/modules.parquet (module order)", [
    C("module", "int64", "key", "module number", entity="module"),
    C("n_genes", "int64", "statistic", "graph/modules n_genes"),
    C("n_plus", "int64", "statistic", "graph/modules n_plus"),
    C("n_minus", "int64", "statistic", "graph/modules n_minus"),
    C("mean_cos_between_arms", "float64", "statistic", f"graph/modules mean_cos_between_arms ({_F3})",
      nullable=True),
    C("arms_opposite", "bool", "statistic", "graph/modules arms_opposite"),
    C("n_dd_with_value", "int64", "statistic", "graph/modules n_dd_with_value (N of the drug-dose lists)"),
    C("n_dd_nan", "int64", "statistic", "drug-doses with a NaN module pooled z"),
    C("colour", "int64", "statistic", "palette index: module number mod 20"),
    _FL], keys=("module",))

MEMBERS = _t("module_members.parquet", "per module and arm code the first map_n_members tokens by member_order", [
    C("module", "int64", "key_ref", "module number", entity="module"),
    C("arm_code", "int64", "statistic", "graph/nodes arm_code of the members"),
    C("pos", "int64", "order", "position in the list (1-based)"),
    C("col", "int64", "key_ref", "the member token", entity="gene"),
    C("member_order", "int64", "order", "graph/nodes member_order"),
    C("axis_proj", "float64", "statistic", f"graph/nodes axis_proj ({_F3})", nullable=True)],
    keys=("module", "col"))

MOD_DRUGS = _t("module_drugs.parquet", "per module the first map_n_mod_drugs drug-doses by module pooled z "
               "descending (sign 1) and ascending (sign -1), then dd; NaN values counted in modules n_dd_nan", [
                   C("module", "int64", "key_ref", "module number", entity="module"),
                   C("sign", "int64", "statistic", "1: descending, -1: ascending"),
                   C("pos", "int64", "order", "position in the list (1-based)"),
                   C("rank", "int64", "order", "competition rank of z"),
                   C("dd", "int64", "key_ref", "the drug-dose", entity="dd"),
                   C("z", "float64", "value", f"graph/module_pooled_z.npy ({_F3})", nullable=True),
                   C("z_unscaled", "float64", "twin", f"graph/module_pooled_z_unscaled.npy ({_F3})", nullable=True,
                     twin_of="z")], keys=("module", "sign", "dd"))

EDGES = _t("edges.parquet", "every row of graph/edges.parquet (unordered pairs col_a < col_b)", [
    C("col_a", "int64", "key_ref", "the smaller rep col", entity="gene"),
    C("col_b", "int64", "key_ref", "the larger rep col", entity="gene"),
    C("cos", "float64", "statistic", f"graph/edges cos ({_F3})", nullable=True),
    C("half_rule_code", "int64", "statistic", "graph/edges half_rule_code; 3: an edge without a relations row")],
    keys=("col_a", "col_b"), pairs=(PairRule("col_a", "col_b"),))

TOUR_GENES = _t("tour_genes.parquet", "per axis of the vector space the map_tour_ends_genes tokens with the largest "
                "and the smallest coordinate (embed/gene_unit.npy), ties by col", [
                    C("axis", "int64", "key", "axis index (0-based)"),
                    C("sign", "int64", "statistic", "1: descending, -1: ascending"),
                    C("pos", "int64", "order", "position (1-based)"),
                    C("col", "int64", "key_ref", "the token", entity="gene"),
                    C("value", "float64", "statistic", f"the coordinate ({_F3})")], keys=("axis", "sign", "pos"))
TOUR_DDS = _t("tour_dds.parquet", "per axis the map_tour_ends_dd drug-doses with the largest and the smallest "
              "coordinate (embed/drugdose_vectors.npy), ties by dd", [
                  C("axis", "int64", "key", "axis index (0-based)"),
                  C("sign", "int64", "statistic", "1: descending, -1: ascending"),
                  C("pos", "int64", "order", "position (1-based)"),
                  C("dd", "int64", "key_ref", "the drug-dose", entity="dd"),
                  C("value", "float64", "statistic", f"the coordinate ({_F3})")], keys=("axis", "sign", "pos"))

DD = _t("dd.parquet", "one row per drug-dose of tables/drugdoses.parquet (dd order)", [
    C("dd", "int64", "key", "drug-dose index", entity="dd"),
    C("drug_rank", "int64", "key_ref", "drug index", entity="drug"),
    C("drug", "string", "label", "drug label", entity="drug", label_field="drug"),
    C("dose", "string", "label", "dose label", entity="dd", label_field="dose"),
    C("conc", "float64", "design", "concentration (6 significant digits)"),
    C("unit", "string", "design", "concentration unit"),
    C("is_vehicle", "bool", "design", "common.is_vehicle of the drug label"),
    C("n_wells", "int64", "design", f"tables/drugdoses n_wells ({_NULL})", nullable=True),
    C("n_genes_up", "int64", "statistic", f"tables/drugdoses n_genes_up ({_NULL})", nullable=True),
    C("n_genes_down", "int64", "statistic", f"tables/drugdoses n_genes_down ({_NULL})", nullable=True),
    C("n_genes_up_unscaled", "int64", "twin", f"tables/drugdoses n_genes_up_unscaled ({_NULL})",
      twin_of="n_genes_up", nullable=True),
    C("n_genes_down_unscaled", "int64", "twin", f"tables/drugdoses n_genes_down_unscaled ({_NULL})",
      twin_of="n_genes_down", nullable=True),
    _FL], keys=("dd",))
LINES_META = _t("lines_meta.parquet", "one row per line of tables/lines.parquet", [
    C("line", "int64", "key", "line index", entity="line"),
    C("cell_name", "string", "label", "cell_name", entity="line", label_field="cell_name"),
    C("cell_line_id", "string", "label", "cell_line_id", entity="line", label_field="cell_line_id"),
    C("line_dd_n", "int64", "statistic", "tables/drug_line_response rows of the line (N of the line card)"),
    C("line_dd_nan", "int64", "statistic", "rows of the line with sel_z NaN (sorted last; counted in the k of N "
      "line)"),
    _FL], keys=("line",))
DRUG_META = _t("drug_meta.parquet", "one row per drug of tables/drugs.parquet", [
    C("drug_rank", "int64", "key", "drug index", entity="drug"),
    C("drug", "string", "label", "drug label", entity="drug", label_field="drug"),
    C("is_vehicle", "bool", "design", "common.is_vehicle"),
    _FL], keys=("drug_rank",))
LINE_DD = _t("line_dd.parquet", "per line the first map_n_line_card drug_line_response rows by sel_z descending "
             "(NaN last), then dd", [
                 C("line", "int64", "key_ref", "the line", entity="line"),
                 C("pos", "int64", "order", "position (1-based)"),
                 C("rank", "int64", "order", "competition rank of sel_z"),
                 C("dd", "int64", "key_ref", "the drug-dose", entity="dd"),
                 C("sel_z", "float64", "statistic", f"drug_line_response sel_z ({_F3})", nullable=True),
                 C("sel_z_unscaled", "float64", "twin", f"drug_line_response sel_z_unscaled ({_F3})", nullable=True,
                   twin_of="sel_z"),
                 C("n_genes", "int64", "statistic", f"drug_line_response n_genes ({_NULL})", nullable=True),
                 C("n_genes_unscaled", "int64", "twin", f"drug_line_response n_genes_unscaled ({_NULL})",
                   nullable=True, twin_of="n_genes"),
                 C("abundance_z", "float64", "statistic", f"drug_line_response abundance_z ({_F3})",
                   nullable=True),
                 C("abundance_z_uncorrected", "float64", "twin", f"drug_line_response abundance_z_uncorrected "
                   f"({_F3})", nullable=True, twin_of="abundance_z"),
                 C("log2_rel_abundance", "float64", "value", f"drug_line_response log2_rel_abundance ({_F3})",
                   nullable=True),
                 C("log2_rel_abundance_uncorrected", "float64", "twin", f"drug_line_response "
                   f"log2_rel_abundance_uncorrected ({_F3})", nullable=True, twin_of="log2_rel_abundance"),
                 _FL], keys=("line", "dd"))
FLAG_LIST = _t("flag_list.parquet", "the registry ids the data show (id order): code, id, level, stage, source, rule "
               "with the thresholds in effect, template, thresholds, record field names", [
                   C("code", "int64", "flag", "code of the id in the flags columns"),
                   C("id", "string", "flag", "registry id"),
                   C("level", "string", "flag", "registry level"),
                   C("stage", "string", "flag", "registry stage"),
                   C("source", "string", "flag", "registry source"),
                   C("rule", "string", "flag_text", "registry rule with the thresholds in effect"),
                   C("template", "string", "flag_text", "registry template"),
                   C("thresholds", "string", "flag_record", "thresholds in effect (name = value)"),
                   C("fields", "string", "flag", "record field names")], keys=("id",))
FLAG_RECORDS = _t("flag_records.parquet", "record fields of the flags set at the rows shown (flags.read_set)", [
    C("level", "string", "flag", "gene, module, dd, drug, line or pair"),
    C("k1", "int64", "flag", "first key"),
    C("k2", "int64", "flag", "second key (-1: none)"),
    C("flag", "int64", "flag", "code into flag_list"),
    C("values", "string", "flag_record", "the record fields as JSON")])

STAMP = _j("stamp.json", "the page's run record: version, run identity, counts, inputs absent, thresholds in effect, "
           "parameters, the stages' recorded rules, the vehicle rule, tour scales, edge counts", [
               C("version", "int64", "statistic", "html_map.VERSION"),
               C("contract", "string", "statistic", "contract version"),
               C("run_id", "string", "option_record", "surfaces.run_id: sha256 of the stamps' stages, versions, "
                 "contracts and options and of the data digests (16 hex characters)", option="*"),
               C("site_url", "string", "option_record", "the explorer address (links.site_url; '' none)",
                 option="site_url"),
               C("explorer_base", "string", "option_record", "the base of the explorer links (the explorer "
                 "replaces it by key in its copy)", option="site_url"),
               C("genes_total", "int64", "statistic", "G"),
               C("genes_drawn", "int64", "statistic", "tokens with finite x and y"),
               C("genes_searchable", "int64", "statistic", "G"),
               C("counts.*", "int64", "statistic", "rows per data key"),
               C("flag_tallies.*", "int64", "flag_tally", "rows of flag_list and flag_records"),
               C("inputs_absent", "list<string>", "statistic", "optional inputs absent"),
               C("inputs_absent.*", "string", "statistic", "one optional input absent"),
               C("thresholds", "json", "flag_record", "thresholds in effect of every id shown", nullable=True),
               C("thresholds.*", "json", "flag_record", "thresholds in effect of one id", nullable=True),
               C("thresholds.*.*", "json", "flag_record", "one threshold in effect", nullable=True),
               C("params.*", "json", "statistic", "the map's display parameters (schema_parts/map.py)"),
               C("params.map_palette.*", "string", "statistic", "one colour of map_palette"),
               C("rules", "json", "statistic", "the recorded rules of the stages the page names (info.json "
                 "parameters and values)", nullable=True),
               C("rules.*", "json", "statistic", "rules of one stage", nullable=True),
               C("rules.*.*", "json", "statistic", "one recorded value", nullable=True),
               C("rules.*.*.*", "json", "statistic", "a value of a nested record (graph counts, partner "
                 "preservation)", nullable=True),
               C("rules.*.*.*.*", "json", "statistic", "a value of a nested record (partner preservation per "
                 "layout)", nullable=True),
               C("vehicle.rule", "string", "option_record", "vehicle rule of the effects stamp", nullable=True,
                 option="vehicle"),
               C("vehicle.value", "string", "option_record", "vehicle prefix or label", nullable=True,
                 option="vehicle"),
               C("tour.*", "json", "statistic", "tour record: reason, k, rows, rows_nan_left_out, scale per axis, "
                 "var_pct per axis, the quantisation rule", nullable=True),
               C("tour.scale.*", "float64", "statistic", "s of one axis: max abs coordinate over the tour rows"),
               C("tour.var_pct.*", "float64", "statistic", "S[a]^2 / sum S^2 x 100 of one axis", nullable=True),
               C("tour_counts.*", "int64", "statistic", "tokens and drug-doses with a vector"),
               C("edges.*", "int64", "statistic", "graph edge counts: rows, unordered pairs, pairs with both ends "
                 "drawn, with an end not drawn, self pairs, non-finite cos"),
               C("why_counts.*", "int64", "statistic", "tokens with (embed_row) and without (no_embed_row) a row in "
                 "embed/genes.parquet"),
               C("comparisons", "string", "statistic", "run, not run or not available (comparisons_view)"),
               C("suite_lists", "bool", "option_record", "with_suite_lists recorded by the xref stage",
                 option="with_suite_lists"),
               C("spread_layouts", "bool", "statistic", "graph/nodes holds xm, ym, xsm, ysm"),
               C("nan_counts", "json", "statistic", "NaN counts per computation", nullable=True),
               C("nan_counts.*", "int64", "statistic", "NaN count of one computation", nullable=True)])
TOUR = _j("tour.json", "the tour rows: k axes, the cols of the drawn tokens with a finite vector (col order) and "
          "base64 of their int8 coordinates", [
              C("k", "int64", "statistic", "axes"),
              C("cols", "list<int64>", "key_ref", "token cols of the tour rows", entity="gene"),
              C("cols.*", "int64", "key_ref", "token col of one tour row", entity="gene"),
              C("q", "string", "statistic", "base64 of int8 round(v / s * 127), rows x k, row-major")])
VAULT = _j("vault.json", "the note paths of vault/.tahoemap-paths.json by kind and key", [
    C("gene.*", "string", "label", "note path of a token", entity="gene", label_field="*"),
    C("dd.*", "string", "label", "note path of a drug-dose", entity="dd", label_field="*"),
    C("drug.*", "string", "label", "note path of a drug", entity="drug", label_field="*"),
    C("line.*", "string", "label", "note path of a line", entity="line", label_field="*"),
    C("module.*", "string", "text", "note path of a module"),
    C("plate.*", "string", "text", "note path of a plate"),
    C("gene", "json", "label", "{} without the vault", entity="gene", label_field="*", nullable=True),
    C("dd", "json", "label", "{} without the vault", entity="dd", label_field="*", nullable=True),
    C("drug", "json", "label", "{} without the vault", entity="drug", label_field="*", nullable=True),
    C("line", "json", "label", "{} without the vault", entity="line", label_field="*", nullable=True),
    C("module", "json", "text", "{} without the vault", nullable=True),
    C("plate", "json", "text", "{} without the vault", nullable=True)])

_X = "xref"
HGNC = "hgnc_match_steps"
UNI = (HGNC, "uniprot_gene_name_match")
COORD = (HGNC, "gtf_gene_name_match", "ensembl_id_choice")
SETS = ("symbol_tokens", HGNC)
CHEMBL = ("name_without_bracket_suffix", "salt_words_removed", "cation_first", "greek_spelt", "combination_parts",
          "chembl_name_lookup")
VLIST = ("symbol_tokens", "symbol_match_published_list", "proteasome_name_pattern")
GENO = ("line_metadata_join", "genotype_hotspot_names")
SYM = {"entity": "gene", "label_field": "symbol"}
X_GENES = _t("genes.parquet", "reference/genes rows (one per col): HGNC identity and the UniProt function text cut "
             "at map_fn_chars characters (label rules of reference/genes.parquet)", [
                 C("col", "int64", "key", "token index", entity="gene"),
                 C("hgnc_symbol", "string", _X, "reference/genes hgnc_symbol", nullable=True, label_rule=HGNC, **SYM),
                 C("hgnc_name", "string", _X, "reference/genes hgnc_name", nullable=True, label_rule=HGNC),
                 C("location", "string", _X, "reference/genes location", nullable=True, label_rule=HGNC),
                 C("aliases", "string", _X, "reference/genes aliases", nullable=True, label_rule=HGNC, key_list="|",
                   **SYM),
                 C("prev_symbols", "string", _X, "reference/genes prev_symbols", nullable=True, label_rule=HGNC,
                   key_list="|", **SYM),
                 C("protein_name", "string", _X, "reference/genes protein_name", nullable=True, label_rule=UNI),
                 C("hgnc_matched_by", "int64", _X, "reference/genes hgnc_matched_by", nullable=True, label_rule=HGNC),
                 C("function", "string", _X, "function_full without isoform tag and evidence references, first "
                   "map_fn_chars characters", label_rule=UNI),
                 C("function_chars", "int64", _X, "characters of the text without the references (N)",
                   label_rule=UNI),
                 C("references_left_out", "int64", _X, "evidence references left out", label_rule=UNI)],
             keys=("col",))
X_PAIRS = _t("pairs.parquet", "xref/crossref/gene_pairs rows of the partner pairs the page shows", [
    C("col_lo", "int64", "key_ref", "lower col", entity="gene"),
    C("col_hi", "int64", "key_ref", "higher col", entity="gene"),
    *[C(c, "json", _X, f"gene_pairs {c} as stored", nullable=True, label_rule=COORD)
      for c in ("same_chrom", "distance_bp", "same_strand")],
    C("string_score", "json", _X, "gene_pairs string_score as stored", nullable=True,
      label_rule=("string_protein_placement",)),
    *[C(c, "json", _X, f"gene_pairs {c} as stored", nullable=True, label_rule=SETS)
      for c in ("n_shared_sets", "shared_hgnc_group")],
    C("paralogue_identity_max", "json", _X, "gene_pairs paralogue_identity_max as stored", nullable=True),
    C("pseudogene_name_rule", "json", _X, "gene_pairs pseudogene_name_rule as stored", nullable=True,
      label_rule=("pseudogene_name_stem", HGNC, "symbol_tokens"))],
    keys=("col_lo", "col_hi"), pairs=(PairRule("col_lo", "col_hi"),))
X_DDS = _t("dds.parquet", "xref/crossref/dds rows: Tahoe and ChEMBL annotations as stored", [
    C("dd", "int64", "key", "drug-dose index", entity="dd"),
    C("drug_rank", "int64", "key_ref", "drug index", entity="drug"),
    C("targets", "string", _X, "dds targets as stored", nullable=True, key_list=", ", **SYM),
    *[C(c, "json", _X, f"dds {c} as stored", nullable=True)
      for c in ("moa-broad", "moa-fine", "human-approved", "clinical-trials", "pubchem_cid")],
    *[C(c, "json", _X, f"dds {c} as stored", nullable=True, label_rule=CHEMBL)
      for c in ("chembl_parent", "chembl_pref_name", "moa_texts", "action_types", "atc_codes")],
    C("tahoe_targets", "json", _X, "dds tahoe_targets as stored", nullable=True, label_rule=("target_text_split",)),
    C("chembl_human_targets", "json", _X, "dds chembl_human_targets as stored", nullable=True,
      label_rule=CHEMBL + (HGNC,))], keys=("dd",))
X_MODULES = _t("modules.parquet", "validation/modules.csv rows: per source the list with the smallest p", [
    C("module", "int64", "key", "module number", entity="module"),
    *[C(f"best_{s}_{f}", "json", _X, f"validation/modules.csv best_{s}_{f}", nullable=True, label_rule=VLIST)
      for s in ("published", "hallmark", "reactome", "hgnc_group", "other", "suite")
      for f in ("vlist", "arm_code", "overlap", "fold", "log10_p", "log10_q", "n_tied")]], keys=("module",))
X_LINES = _t("lines.parquet", "xref/genotype/lines rows", [
    C("line", "int64", "key", "line index", entity="line"),
    *[C(c, "json", _X, f"xref/genotype/lines {c}", nullable=True, label_rule=GENO)
      for c in ("recorded", "n_records", "n_genes_recorded", "organ")]], keys=("line",))
X_RECORDS = _t("records.parquet", "xref/genotype/records rows as stored (line, then record_digest)", [
    C("line", "int64", "key_ref", "line index", entity="line"),
    C("record_digest", "json", _X, "records record_digest", nullable=True, label_rule=GENO),
    C("rec_gene", "json", _X, "records rec_gene", nullable=True, label_rule=GENO, **SYM),
    *[C(c, "json", _X, f"records {c}", nullable=True, label_rule=GENO)
      for c in ("rec_zygosity", "rec_variant_type", "rec_change")]], keys=("line", "record_digest"),
    row_rule="line_metadata_join")
X_SUITE = _t("suite_drug_classes.parquet", "xref/crossref/suite_drug_classes rows (only with --with-suite-lists)", [
    C("drug_rank", "int64", "key_ref", "drug index", entity="drug"),
    C("class_key", "json", _X, "suite_drug_classes class_key", nullable=True),
    *[C(c, "json", _X, f"suite_drug_classes {c}", nullable=True, label_rule=CHEMBL)
      for c in ("route", "rule_index", "matched_text")]], keys=("drug_rank", "class_key", "route", "rule_index",
                                                             "matched_text"), row_rule="xref")
CCL = ("symbol_match_published_list", "symbol_tokens", HGNC, "proteasome_name_pattern")
X_CC = _t("cc_share.parquet", "xref/effects/cc_share and cc_share_W0 at the drug rows the page shows (col, dd)", [
    C("col", "int64", "key_ref", "the token", entity="gene"),
    C("dd", "int64", "key_ref", "the drug-dose", entity="dd"),
    C("cc_share", "float64", _X, "xref/effects/cc_share.npy[dd, col] (3 significant digits)", nullable=True,
      label_rule=CCL),
    C("cc_share_W0", "float64", _X, "xref/effects/cc_share_W0.npy[dd, col] (3 significant digits)", nullable=True,
      label_rule=CCL)], keys=("col", "dd"))
X_FLAGS = _t("xref_flags.parquet", "flags computed from cross-references at the rows the page shows: level (gene, "
             "dd_gene, line_gene, pair, module, dd, drug, line), keys, codes into xref_flag_list", [
                 C("level", "string", "flag", "the row kind"),
                 C("k1", "int64", "flag", "first key"),
                 C("k2", "int64", "flag", "second key (-1: none)"),
                 C("flags", "list<int64>", "flag", "codes into xref_flag_list")], keys=("level", "k1", "k2"),
                package="xref", row_rule="xref")
X_FLAG_LIST = _t("xref_flag_list.parquet", "the registry ids of xref_flags (id order)", [
    C("code", "int64", "flag", "code of the id"),
    C("id", "string", "flag", "registry id"),
    C("level", "string", "flag", "registry level"),
    C("stage", "string", "flag", "registry stage"),
    C("source", "string", "flag", "registry source"),
    C("rule", "string", "flag_text", "registry rule with the thresholds in effect"),
    C("template", "string", "flag_text", "registry template"),
    C("thresholds", "string", "flag_record", "thresholds in effect"),
    C("fields", "string", "flag", "record field names")], keys=("id",), package="xref", row_rule="xref")
X_FLAG_RECORDS = _t("xref_flag_records.parquet", "record fields of the xref flags set at the rows shown", [
    C("level", "string", "flag", "gene, module, dd, drug, line or pair"),
    C("k1", "int64", "flag", "first key"),
    C("k2", "int64", "flag", "second key (-1: none)"),
    C("flag", "int64", "flag", "code into xref_flag_list"),
    C("values", "string", "flag_record", "the record fields as JSON")], keys=("level", "k1", "k2", "flag"),
    package="xref", row_rule="xref")

INNER_SPECS = {
    DATA: [GENES, PARTNERS, DRUGS, LINES, MODULES, MEMBERS, MOD_DRUGS, EDGES, TOUR_GENES, TOUR_DDS, DD, LINES_META,
           DRUG_META, LINE_DD, FLAG_LIST, FLAG_RECORDS, STAMP, TOUR, VAULT],
    XREF: [X_GENES, X_PAIRS, X_DDS, X_MODULES, X_LINES, X_RECORDS, X_SUITE, X_CC, X_FLAGS, X_FLAG_LIST,
           X_FLAG_RECORDS],
}

_PARAMS = (
    ("map_n_partners", "MAP_N_PARTNERS", "rows", "partner rows per token"),
    ("map_n_drugs", "MAP_N_DRUGS", "rows", "drug-dose rows per token and sign of z"),
    ("map_n_lines", "MAP_N_LINES", "rows", "line rows per token"),
    ("map_n_mod_drugs", "MAP_N_MOD_DRUGS", "rows", "drug-doses per module and direction"),
    ("map_n_members", "MAP_N_MEMBERS", "rows", "members per module arm"),
    ("map_n_search", "MAP_N_SEARCH", "rows", "search matches listed before k of N"),
    ("map_n_line_card", "MAP_N_LINE_CARD", "rows", "drug-doses of a line card"),
    ("map_fn_chars", "MAP_FN_CHARS", "characters", "characters of a function text"),
    ("map_inline_max_mb", "MAP_INLINE_MAX_MB", "MiB", "largest data object kept inline in the page"),
    ("map_part_max_mb", "MAP_PART_MAX_MB", "MiB", "largest part file"),
    ("map_mod_labels", "MAP_MOD_LABELS", "modules", "modules whose number is drawn on the maps (1 to this)"),
    ("map_label_cap", "MAP_LABEL_CAP", "labels", "labels per physics view"),
    ("map_nbr_max", "MAP_NBR_MAX", "tokens", "default largest neighbourhood"),
    ("map_tour_ends_genes", "MAP_TOUR_ENDS_GENES", "rows", "tokens at each end of a tour axis"),
    ("map_tour_ends_dd", "MAP_TOUR_ENDS_DD", "rows", "drug-doses at each end of a tour axis"),
    ("map_palette", "MAP_PALETTE", "colours", "module colours by module number mod 20"),
    ("map_phys_alpha_min", "MAP_PHYS_ALPHA_MIN", "", "physics alphaMin"),
    ("map_phys_alpha_decay", "MAP_PHYS_ALPHA_DECAY", "", "physics alphaDecay = 1 - 0.002 ** (1 / 300)"),
    ("map_phys_v_decay", "MAP_PHYS_V_DECAY", "", "physics vDecay (velocity decay)"),
    ("map_phys_rep", "MAP_PHYS_REP", "", "physics rep (repulsion)"),
    ("map_phys_spr", "MAP_PHYS_SPR", "", "physics spr (spring strength)"),
    ("map_phys_centre", "MAP_PHYS_CENTRE", "", "physics centre pull"),
    ("map_phys_theta2", "MAP_PHYS_THETA2", "", "physics theta2 (Barnes-Hut)"),
    ("map_phys_s0", "MAP_PHYS_S0", "pixels", "physics s0 (rest length unit)"),
    ("map_phys_push_len", "MAP_PHYS_PUSH_LEN", "", "physics pushLen (rest lengths of a push spring)"),
    ("map_phys_dmin2", "MAP_PHYS_DMIN2", "", "physics dmin2 (smallest squared distance)"),
    ("map_phys_maxd", "MAP_PHYS_MAXD", "levels", "physics MAXD (quadtree depth)"),
    ("map_seed_jiggle", "MAP_SEED_JIGGLE", "", "seed of the physics jiggle LCG"),
    ("map_seed_placement", "MAP_SEED_PLACEMENT", "", "seed of the placement (plus the number of tokens)"),
    ("map_seed_tour", "MAP_SEED_TOUR", "", "seed of the tour planes"),
)
PARAMS = [Param(name=n, stage="map", module="tahoemap.html_map", attr=a, definition=d, unit=u, package=PACKAGE,
                kind="display") for n, a, u, d in _PARAMS]

XREF_USES = [
    XrefUse(consumer="tahoemap.html_map",
            reads=("reference/genes.parquet", "xref/info.json", "xref/effects/info.json", "xref/crossref/info.json",
                   "xref/effects/cc_share.npy", "xref/effects/cc_share_W0.npy",
                   "xref/genotype/info.json", "xref/crossref/gene_pairs.parquet",
                   "xref/crossref/dds.parquet", "xref/crossref/suite_drug_classes.parquet",
                   "xref/genotype/lines.parquet", "xref/genotype/records.parquet"),
            columns=("*",)),
]
