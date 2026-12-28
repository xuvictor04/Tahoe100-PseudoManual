"""Schema part of package vault (contract 6.1; 70-surfaces 3.1, 3.2, 12.1): the files of stage vault, its display
parameters and the cross-reference files it reads through xref_registry. Its existence marks the package landed.

Every Markdown note: kind md, text_rule labels_mapped (labels replaced by base labels before comparing), flag text in
lines starting `Flags:`, the frontmatter line `flags:` and columns headed `Flags`; cross-reference text in lines
starting `Cross-reference:`, the frontmatter line `xref:` and columns headed `Xref`; the ids of flags computed from
cross-references in lines starting `Cross-reference flags` and the frontmatter line `xref_flags:` (both marks); the
vehicle rule on lines starting `Vehicle:` and the stamp options on lines starting `Option `. The alphabetical look-up
indexes hold the rows of a file compared unit by unit (certified_by): Genes A-Z the rows of Genes by col, Drugs and
Cell lines the keys and paths of .tahoemap-paths.json."""
from tahoemap.schema import Col, FileSpec, Param
from tahoemap.xref_registry import XrefUse

PACKAGE = "vault"
V = "vault"

FLAG_MARKS = (r"(?m)^Flags:.*$", r"(?m)^flags: .*$", r"(?m)^Cross-reference flags.*$", r"(?m)^xref_flags: .*$")
XREF_MARKS = (r"(?m)^Cross-reference:.*$", r"(?m)^xref: .*$", r"(?m)^Cross-reference flags.*$",
              r"(?m)^xref_flags: .*$")
OPTION_MARKS = (r"(?m)^Vehicle: .*$", r'<[^>]*class="[^"]*tm-option[^"]*"[^>]*>.*?</',
                r"(?m)^Option [a-z_]+ [a-z_]+: .*$")
# label rules of the cross-reference units the notes show (CV5): their values follow label text in variants N and K
TEXT_LABEL_RULES = ("hgnc_match_steps", "gtf_gene_name_match", "ensembl_id_choice", "uniprot_gene_name_match",
                    "symbol_tokens", "pseudogene_name_stem", "string_protein_placement", "symbol_match_published_list",
                    "name_without_bracket_suffix", "salt_words_removed", "cation_first", "greek_spelt",
                    "combination_parts", "chembl_name_lookup", "target_text_split")


def _md(path, definition, certified_by=(), required=True):
    return FileSpec(path=f"{V}/{path}", stage="vault", package=PACKAGE, kind="md", definition=definition,
                    columns=(Col("*", "string", "text", "generated Markdown text: numbers with their definitions, "
                                 "flag ids, cross-reference blocks after the numbers"),),
                    text_rule="labels_mapped", flag_text_marks=FLAG_MARKS, xref_text_marks=XREF_MARKS,
                    option_text_marks=OPTION_MARKS, text_label_rules=TEXT_LABEL_RULES, certified_by=certified_by,
                    required=required)


_PATH_DEF = ("note path under vault/ built from the entity's title (labels; 3.4) and its folder, '#Dose dd <dd>' "
             "for a drug-dose")
FILESPECS = [
    _md("Home.md", "run facts (stage versions, options of the stamps), counts, flag tallies by stage, the largest "
        "modules by n_genes (k of N), links to the indexes"),
    _md("How to read this vault.md", "generated: the sections of each note kind with the definitions of their "
        "columns from the FileSpecs, the list rules, the display parameters, the vehicle rule and the flag legend of "
        "every registry id"),
    _md("Genes/G*/{gene}.md", "one note per gene token with its own data (gene_key_tie_size 1): frontmatter, At a "
        "glance, token, pooled counts, drug-doses by z, lines, single cells, vector space, predicted z, partners, "
        "module, module pooled z, comparisons, then the cross-reference blocks X1-X4 and the flag legend (3.3)"),
    _md("Genes/tie groups/*.md", "one note per gene_key tie group of two or more tokens (title T<col>, col of the "
        "first member): every member, then the sections of the first member"),
    _md("Drugs/{drug}.md", "one note per drug: D1, D2, per dose (heading 'Dose dd <dd>') P1-P7 and the comparisons, "
        "then X5-X7 and X10 per dose"),
    _md("Cell lines/{line}.md", "one note per line: L1-L7, comparisons, X8, X9, X10L"),
    _md("Plates/*.md", "one note per plate: its tables/plates row, the 8 x 12 grid of slots (dd of the well), every "
        "well with reads_total, umi_total, the medians over genes of W2 and W1, flag ids, the plate-dose groups"),
    _md("Modules/*.md", "one note per module of graph/modules.parquet: its row, members per arm by member_order, "
        "module pooled z both ways, lines by module_line_spread, X4 and X11"),
    FileSpec(path=f"{V}/Modules/*.canvas", stage="vault", package=PACKAGE, kind="canvas",
             definition="JSON Canvas of a module: one text node per member (id col:<col>) at its graph position "
                        "scaled to a grid, colour by side_code, members without coordinates listed in one node",
             columns=(Col("*", "json", "text", "canvas nodes (id, type, text, position, size, colour) and edges"),),
             text_rule="labels_mapped"),
    _md("Indexes/Genes by col *.md", "every gene token by col: col, symbol, token_id, note link, reads_total; "
        "vault_names_per_index rows per file"),
    _md("Indexes/Genes A-Z *.md", "the rows of 'Genes by col' ordered by symbol, then col (a look-up index, R7)",
        certified_by=(f"{V}/Indexes/Genes by col *.md:*",)),
    _md("Indexes/Drugs.md", "every drug by label, then drug_rank, with its note link (a look-up index, R7)",
        certified_by=(f"{V}/.tahoemap-paths.json:drug.*",)),
    _md("Indexes/Cell lines.md", "every line by cell_name, then line, with its note link (a look-up index, R7)",
        certified_by=(f"{V}/.tahoemap-paths.json:line.*",)),
    _md("Indexes/Plates.md", "every plate by plate with its label and note link"),
    _md("Indexes/Modules.md", "every module by module with n_genes, n_plus, n_minus and its note link"),
    _md("Indexes/Drugs by annotation.md", "cross-reference index: the drugs of each moa-fine value of "
        "xref/crossref/drugs.parquet, by drug_rank"),
    _md("Indexes/Cell lines by organ.md", "cross-reference index: the lines of each organ value of "
        "xref/genotype/lines.parquet, by line"),
    FileSpec(path=f"{V}/.obsidian/app.json", stage="vault", package=PACKAGE, kind="json",
             definition="Obsidian settings: no ignore filter",
             columns=(Col("userIgnoreFilters", "json", "text", "empty list: no note is hidden from search"),)),
    FileSpec(path=f"{V}/.obsidian/graph.json", stage="vault", package=PACKAGE, kind="json",
             definition="Obsidian graph view settings: no search filter, orphans shown",
             columns=(Col("collapse-filter", "bool", "text", "filter panel collapsed"),
                      Col("search", "string", "text", "graph search filter (empty)"),
                      Col("showTags", "bool", "text", "tags drawn as nodes"),
                      Col("showAttachments", "bool", "text", "attachments drawn as nodes"),
                      Col("hideUnresolved", "bool", "text", "unresolved links hidden"),
                      Col("showOrphans", "bool", "text", "notes without links drawn"))),
    FileSpec(path=f"{V}/.tahoemap-paths.json", stage="vault", package=PACKAGE, kind="json",
             definition="the note path of every key: gene (every col: its note or tie-group note), drug, dd, line, "
                        "plate, module (read by the explorer and the map)",
             columns=(Col("generated_by", "string", "text", "the writing module"),
                      Col("version", "int64", "statistic", "vault.VERSION"),
                      Col("root", "string", "text", "the folder of the vault under OUT"),
                      Col("site_url", "string", "option_record", "the explorer address the notes link to ('' none)",
                          option="site_url"),
                      Col("gene.*", "string", "label", _PATH_DEF, entity="gene", label_field="*"),
                      Col("drug.*", "string", "label", _PATH_DEF, entity="drug", label_field="*"),
                      Col("dd.*", "string", "label", _PATH_DEF, entity="dd", label_field="*"),
                      Col("line.*", "string", "label", _PATH_DEF, entity="line", label_field="*"),
                      Col("plate.*", "string", "text", "note path of a plate (title Plate <plate + 1>)"),
                      Col("module.*", "string", "text", "note path of a module (title M<id>)"))),
    FileSpec(path=f"{V}/.tahoemap-manifest.json", stage="vault", package=PACKAGE, kind="json",
             definition="every file the stage wrote with its bytes and sha256, and the run identity",
             columns=(Col("generated_by", "string", "text", "the writing module"),
                      Col("version", "int64", "statistic", "vault.VERSION"),
                      Col("run_id", "string", "option_record", "surfaces.run_id: sha256 of the stamps' stages, "
                          "versions, contracts and options and of the data digests of genes and drug-doses (first 16 "
                          "hex characters)", option="*"),
                      Col("files", "json", "label", "every written file in path order: one record of path, bytes and "
                          "sha256 per file", entity="drug", label_field="*"),
                      Col("files.*.path", "string", "label", "path of a written file under vault/ (titles hold "
                          "gene, drug and line labels; compared as the drug label rule of every relabel variant)",
                          entity="drug", label_field="*"),
                      Col("files.*.bytes", "int64", "run_fact", "digest of a file compared unit by unit elsewhere: "
                          "its size", unit="bytes"),
                      Col("files.*.sha256", "string", "run_fact", "digest of a file compared unit by unit elsewhere: "
                          "its sha256"))),
]

_PARAMS = (
    ("vault_n_pred", "VAULT_N_PRED", "drug-doses of the predicted-z table per direction"),
    ("vault_n_glance", "VAULT_N_GLANCE", "rows of each At a glance list"),
    ("vault_n_single", "VAULT_N_SINGLE", "single cells in At a glance"),
    ("vault_n_drugs", "VAULT_N_DRUGS", "drug-doses per z list of a gene note"),
    ("vault_n_partners", "VAULT_N_PARTNERS", "partners per sign of cos in a gene note"),
    ("vault_n_near_drugs", "VAULT_N_NEAR_DRUGS", "drug-doses by cos_pooled per dose of a drug note"),
    ("vault_n_genes_dose", "VAULT_N_GENES_DOSE", "gene tokens per z list of a dose"),
    ("vault_n_line_list", "VAULT_N_LINE_LIST", "rows of the line and drug-dose lists"),
    ("vault_n_own_level", "VAULT_N_OWN_LEVEL", "tokens per baseline specificity list of a line note"),
    ("vault_n_mod_drugs", "VAULT_N_MOD_DRUGS", "drug-doses per direction of a module pooled z list"),
    ("vault_n_members", "VAULT_N_MEMBERS", "members per arm of a module list"),
    ("vault_n_similar", "VAULT_N_SIMILAR", "similar drug-doses listed"),
    ("vault_n_units", "VAULT_N_UNITS", "genotype records and units per line note"),
    ("vault_n_organs", "VAULT_N_ORGANS", "organ rows per drug-dose and line"),
    ("vault_n_components", "VAULT_N_COMPONENTS", "components per direction of a line note"),
    ("vault_n_comparisons", "VAULT_N_COMPARISONS", "comparisons rows per list"),
    ("vault_home_modules", "VAULT_HOME_MODULES", "modules listed on Home"),
    ("vault_genes_per_folder", "VAULT_GENES_PER_FOLDER", "gene notes per folder Genes/G<NN> (NN = col // this)"),
    ("vault_names_per_index", "VAULT_NAMES_PER_INDEX", "rows per gene index file"),
    ("vault_max_text", "VAULT_MAX_TEXT", "characters of a registry text before '... (k of N characters)'"),
    ("canvas_span", "CANVAS_SPAN", "members drawn per module canvas"),
    ("canvas_node_w", "CANVAS_NODE_W", "canvas node width"),
    ("canvas_node_h", "CANVAS_NODE_H", "canvas node height"),
    ("canvas_grid_x", "CANVAS_GRID_X", "canvas grid cell width"),
    ("canvas_grid_y", "CANVAS_GRID_Y", "canvas grid cell height"),
)
PARAMS = [Param(name=n, stage="vault", module="tahoemap.vault", attr=a, definition=d,
                unit="pixels" if n.startswith("canvas_") and n != "canvas_span" else "rows", package=PACKAGE,
                kind="display") for n, a, d in _PARAMS]

XREF_USES = [
    XrefUse(consumer="tahoemap.vault",
            reads=("xref/info.json", "reference/genes.parquet", "reference/annotations.parquet",
                   "reference/drugs*.parquet",
                   "reference/drug_annotations.parquet", "xref/crossref/*.parquet", "xref/effects/genes.parquet",
                   "xref/effects/cc_share.npy", "xref/effects/modules.parquet", "xref/effects/module_drugdoses.parquet",
                   "xref/genotype/*.parquet", "xref/genotype/response/*"),
            columns=("*",)),
]
